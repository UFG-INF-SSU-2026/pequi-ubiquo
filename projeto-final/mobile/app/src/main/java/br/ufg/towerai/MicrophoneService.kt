package br.ufg.towerai

import android.Manifest
import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTimestamp
import android.media.MediaRecorder
import android.os.IBinder
import android.os.SystemClock
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.math.log10

class MicrophoneService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val lock = Any()
    private var recorder: AudioRecord? = null
    private var expiresAt = 0L
    private val screen = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.action == Intent.ACTION_SCREEN_OFF) disarm()
        }
    }

    override fun onCreate() {
        super.onCreate()
        ContextCompat.registerReceiver(this, screen, IntentFilter(Intent.ACTION_SCREEN_OFF),
            ContextCompat.RECEIVER_NOT_EXPORTED)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel(CHANNEL, "Microfone da sala", NotificationManager.IMPORTANCE_LOW))
        val notification = Notification.Builder(this, CHANNEL)
            .setContentTitle("Tower AI")
            .setContentText("Microfone disponível para a reunião")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setOngoing(true)
            .build()
        try {
            startForeground(41, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
            instance = this
            available.value = true
        } catch (_: SecurityException) {
            disarm()
        }
        return START_NOT_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null

    internal suspend fun capture(deadline: Long, onSamples: (ShortArray, Int) -> Unit = { _, _ -> }): Boolean =
        record(deadline, false, onSamples = onSamples)

    internal suspend fun captureChannel(deadline: Long, onTimedSamples: (ShortArray, Int, Long) -> Unit): Boolean =
        record(deadline, false, onTimedSamples = onTimedSamples) { _, _ -> }

    internal suspend fun sense(deadline: Long, onSamples: (ShortArray, Int) -> Unit): Boolean {
        synchronized(lock) {
            if (sensing.value && expiresAt > SystemClock.elapsedRealtime()) {
                expiresAt = maxOf(expiresAt, deadline)
                return true
            }
            if (capturing.value) return false
        }
        return record(deadline, true, onSamples = onSamples)
    }

    @SuppressLint("MissingPermission")
    private suspend fun record(
        deadline: Long, passive: Boolean,
        onTimedSamples: ((ShortArray, Int, Long) -> Unit)? = null,
        onSamples: (ShortArray, Int) -> Unit,
    ): Boolean {
        val ready = CompletableDeferred<Boolean>()
        val audio = synchronized(lock) {
            if (!available.value || deadline <= SystemClock.elapsedRealtime() || !permission()) return false
            stopCapture()
            val minimum = AudioRecord.getMinBufferSize(16_000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
            if (minimum <= 0) return false
            val source = runCatching {
                val manager = getSystemService(AudioManager::class.java)
                val raw = onTimedSamples != null && manager.getProperty(
                    AudioManager.PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED,
                ) == "true"
                val input = if (raw) MediaRecorder.AudioSource.UNPROCESSED else MediaRecorder.AudioSource.VOICE_RECOGNITION
                AudioRecord(input, 16_000, AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT, maxOf(minimum, 3_200))
            }.getOrNull() ?: return false
            recorder = source
            expiresAt = deadline
            source
        }
        scope.launch {
            var interrupted = false
            try {
                synchronized(lock) {
                    if (recorder !== audio) return@launch
                    audio.startRecording()
                }
                val samples = ShortArray(640)
                val hardwareTimestamp = AudioTimestamp()
                var samplesRead = 0L
                var estimatedOrigin: Long? = null
                val manager = getSystemService(AudioManager::class.java)
                while (true) {
                    if (!permission() || manager.mode == AudioManager.MODE_IN_CALL ||
                        manager.mode == AudioManager.MODE_IN_COMMUNICATION) {
                        interrupted = true
                        break
                    }
                    val read = synchronized(lock) {
                        if (recorder !== audio || SystemClock.elapsedRealtime() >= expiresAt) return@launch
                        if (audio.activeRecordingConfiguration?.isClientSilenced == true) {
                            interrupted = true
                            AudioRecord.ERROR
                        } else {
                            val size = audio.read(samples, 0, samples.size, AudioRecord.READ_NON_BLOCKING)
                            if (size > 0) {
                                updateSignalLevel(samples, size)
                                onSamples(samples, size)
                                if (onTimedSamples != null) {
                                    if (audio.getTimestamp(hardwareTimestamp, AudioTimestamp.TIMEBASE_MONOTONIC) ==
                                        AudioRecord.SUCCESS) {
                                        estimatedOrigin = hardwareTimestamp.nanoTime -
                                            hardwareTimestamp.framePosition * 62_500L
                                    }
                                    val origin = estimatedOrigin ?: (System.nanoTime() -
                                        (samplesRead + size) * 62_500L).also { estimatedOrigin = it }
                                    onTimedSamples(samples, size, origin + samplesRead * 62_500L)
                                    samplesRead += size
                                }
                                if (!ready.isCompleted) {
                                    if (passive) sensing.value = true else capturing.value = true
                                    ready.complete(true)
                                }
                            }
                            size
                        }
                    }
                    if (read < 0) {
                        interrupted = true
                        break
                    }
                    if (read == 0) delay(10)
                }
            } catch (_: IllegalStateException) {
                interrupted = true
            } catch (_: SecurityException) {
                interrupted = true
            } finally {
                ready.complete(false)
                synchronized(lock) {
                    if (recorder === audio) {
                        stopCapture()
                        if (interrupted) disarm()
                    }
                }
            }
        }
        return withTimeoutOrNull(minOf(1_500, maxOf(1, deadline - SystemClock.elapsedRealtime()))) {
            ready.await()
        } == true
    }

    internal fun renew(deadline: Long): Boolean = synchronized(lock) {
        if (!capturing.value || SystemClock.elapsedRealtime() >= expiresAt) return false
        expiresAt = deadline
        true
    }

    private fun updateSignalLevel(samples: ShortArray, size: Int) {
        var energy = 0L
        for (index in 0 until size) {
            val sample = samples[index].toLong()
            energy += sample * sample
        }
        val power = energy / (size * 32_768.0 * 32_768.0)
        val measured = if (power == 0.0) 0f else ((10 * log10(power) + 48) / 42).coerceIn(0.0, 1.0).toFloat()
        val previous = level.value
        val smoothed = if (measured >= previous) measured else previous * .7f + measured * .3f
        level.value = if (smoothed < .015f) 0f else smoothed
    }

    internal fun stopCapture() = synchronized(lock) {
        val audio = recorder
        recorder = null
        expiresAt = 0
        if (audio != null) {
            if (audio.recordingState == AudioRecord.RECORDSTATE_RECORDING) audio.stop()
            audio.release()
        }
        capturing.value = false
        sensing.value = false
        level.value = 0f
    }

    internal fun stopSensing() = synchronized(lock) {
        if (sensing.value) stopCapture()
    }

    internal fun disarm() {
        available.value = false
        stopCapture()
        stopSelf()
    }

    override fun onDestroy() {
        disarm()
        instance = null
        unregisterReceiver(screen)
        scope.cancel()
        super.onDestroy()
    }

    private fun permission() = ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) ==
        PackageManager.PERMISSION_GRANTED

    companion object {
        private const val CHANNEL = "tower-room-microphone"
        @Volatile internal var instance: MicrophoneService? = null
            private set
        private val available = MutableStateFlow(false)
        private val capturing = MutableStateFlow(false)
        private val sensing = MutableStateFlow(false)
        private val level = MutableStateFlow(0f)
        internal val isAvailable = available.asStateFlow()
        internal val isCapturing = capturing.asStateFlow()
        internal val isSensing = sensing.asStateFlow()
        internal val signalLevel = level.asStateFlow()
    }
}
