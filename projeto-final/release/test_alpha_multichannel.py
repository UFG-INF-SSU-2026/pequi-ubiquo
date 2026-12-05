from pathlib import Path
from subprocess import CompletedProcess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import call, patch

from huggingface_hub.errors import GatedRepoError

import alpha
import docker_runtime
import provision


class LaunchModes(TestCase):
    def launch(self, *options):
        with TemporaryDirectory() as temp:
            whisper = Path(temp)
            env = {"TOWER_WEB_ORIGIN": "http://127.0.0.1:8780", "TOWER_HTTPS_BIND": "127.0.0.1"}
            qwen = "http://127.0.0.1:8080"
            with (patch.object(sys, "argv", ["alpha.py", "subir", *options]),
                  patch.object(alpha, "environment", return_value=env),
                  patch.object(alpha, "ensure_docker"),
                  patch.object(alpha, "prepare_images"),
                  patch.object(alpha, "run"),
                  patch.object(alpha, "prepare_database"),
                  patch.object(alpha, "serve") as serve,
                  patch.object(provision, "prepare_multichannel",
                               return_value=(whisper, Path("qwen.gguf"), Path("llama-server"))) as prepare,
                  patch.object(provision, "start_model_server", return_value=(qwen, object())) as eager_qwen):
                alpha.main()
                workers, actual_env, monitor = serve.call_args.args
                self.assertFalse(monitor)
                eager_qwen.assert_not_called()
                return workers, actual_env, prepare.call_count

    def test_plain_start_launches_multichannel_and_minutes_worker(self):
        workers, env, prepared = self.launch()
        self.assertEqual(env["TOWER_MULTICHANNEL"], "1")
        self.assertEqual(prepared, 1)
        self.assertEqual(env["TOWER_MINUTES_GGUF"], "qwen.gguf")
        self.assertEqual(env["TOWER_MINUTES_CPU_SERVER"], "llama-server")
        self.assertIn(("Atas", "-m", "tower_minutes.worker"), workers)
        self.assertFalse(any("tower_stt.worker" in entry for entry in workers))

    def test_explicit_qwen_url_keeps_the_remote_model_lifecycle(self):
        workers, env, prepared = self.launch("--qwen", "http://127.0.0.1:8081")
        self.assertEqual(prepared, 1)
        self.assertNotIn("TOWER_MINUTES_GGUF", env)
        self.assertEqual(env["TOWER_MINUTES_MODEL_URL"], "http://127.0.0.1:8081")
        self.assertIn(("Atas", "-m", "tower_minutes.worker"), workers)

    def test_capture_only_skips_model_provisioning(self):
        workers, env, prepared = self.launch("--captura-apenas")
        self.assertEqual(env["TOWER_MULTICHANNEL"], "0")
        self.assertEqual(prepared, 0)
        self.assertFalse(any("tower_minutes.worker" in entry for entry in workers))

    def test_single_source_whisper_is_still_explicitly_available(self):
        with TemporaryDirectory() as temp:
            workers, env, prepared = self.launch("--fonte-unica", "--whisper", temp)
        self.assertEqual(env["TOWER_MULTICHANNEL"], "0")
        self.assertEqual(prepared, 0)
        self.assertIn(("Whisper", "-m", "tower_stt.worker"), workers)


class FirstStartup(TestCase):
    def test_downloads_missing_compose_image_and_reuses_existing_image(self):
        compose = ("docker", "compose", "-p", "test-tower")
        env = {"PATH": "/example"}
        directory = Path("test")
        with (patch.object(docker_runtime.subprocess, "check_output", return_value="rabbitmq:4.4.1\npostgres:18.7\n") as images,
              patch.object(docker_runtime.subprocess, "run") as docker):
            docker.side_effect = [CompletedProcess([], 1), CompletedProcess([], 0), CompletedProcess([], 0)]
            docker_runtime.prepare_images(compose, directory, env)
        images.assert_called_once_with([*compose, "config", "--images"], cwd=directory, env=env, text=True)
        self.assertEqual(docker.call_args_list, [
            call(["docker", "image", "inspect", "rabbitmq:4.4.1"], env=env, capture_output=True),
            call(["docker", "pull", "rabbitmq:4.4.1"], env=env, check=True),
            call(["docker", "image", "inspect", "postgres:18.7"], env=env, capture_output=True),
        ])

    def test_requests_hidden_token_when_access_is_gated_and_reuses_checkpoint(self):
        with TemporaryDirectory() as temporary:
            data = Path(temporary)
            destination = data / "model"
            destination.mkdir()

            def download(_, **options):
                if "token" not in options:
                    response = SimpleNamespace(headers={}, request=None)
                    raise GatedRepoError("Acesso restrito", response=response)
                self.assertEqual(options["token"], "test-token")
                (destination / "config.yaml").write_text("config")

            with (patch("huggingface_hub.snapshot_download", side_effect=download) as hub,
                  patch.object(provision.sys.stdin, "isatty", return_value=True),
                  patch.object(provision, "getpass", return_value="test-token") as prompt):
                for _ in range(2):
                    self.assertEqual(provision.checkpoint(data, destination, repo=provision.PYANNOTE_REPO,
                                                          files=("config.yaml",)), destination.resolve())
            self.assertEqual(hub.call_count, 2)
            prompt.assert_called_once()


if __name__ == "__main__":
    main()
