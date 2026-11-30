package br.ufg.towerai

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioManager
import android.os.SystemClock
import androidx.core.content.ContextCompat
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test

class MicrophoneServiceTest {
    @Test
    fun callModeDisarmsARecordingAndDoesNotReopenIt() = runBlocking {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        instrumentation.uiAutomation.grantRuntimePermission(context.packageName, Manifest.permission.RECORD_AUDIO)
        val manager = context.getSystemService(AudioManager::class.java)
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                ContextCompat.startForegroundService(activity, Intent(activity, MicrophoneService::class.java))
            }
            val service = withTimeout(3_000) {
                while (!MicrophoneService.isAvailable.value) delay(20)
                checkNotNull(MicrophoneService.instance)
            }
            val original = manager.mode
            instrumentation.uiAutomation.adoptShellPermissionIdentity(Manifest.permission.MODIFY_AUDIO_SETTINGS)
            try {
                assertTrue(service.capture(SystemClock.elapsedRealtime() + 6_000))
                manager.mode = AudioManager.MODE_IN_COMMUNICATION
                withTimeout(2_000) {
                    while (MicrophoneService.isAvailable.value) delay(20)
                }
                assertFalse(MicrophoneService.isCapturing.value)
            } finally {
                manager.mode = original
                instrumentation.uiAutomation.dropShellPermissionIdentity()
                service.disarm()
            }
            delay(200)
            assertFalse(MicrophoneService.isCapturing.value)
        }
    }

    @Test
    fun micIsUnavailableWhenRuntimePermissionWasRevoked() = runBlocking {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        assumeTrue(ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) !=
            PackageManager.PERMISSION_GRANTED)
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                runCatching {
                    ContextCompat.startForegroundService(activity, Intent(activity, MicrophoneService::class.java))
                }
            }
            delay(500)
            assertFalse(MicrophoneService.isAvailable.value)
            assertFalse(MicrophoneService.isCapturing.value)
        }
    }
}
