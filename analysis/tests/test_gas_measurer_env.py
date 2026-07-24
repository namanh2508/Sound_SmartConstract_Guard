import os
import tempfile
import unittest
from pathlib import Path
import importlib.util

MODULE_PATH = Path(__file__).resolve().parents[1] / "gas_measurer.py"
spec = importlib.util.spec_from_file_location("gas_measurer", MODULE_PATH)
gas_measurer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gas_measurer)


class GasMeasurerEnvTests(unittest.TestCase):
    def test_load_environment_variables_reads_dotenv_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env_path = Path(tmpdir) / ".env"
            env_path.write_text("MAINNET_RPC_URL=https://example.com\n", encoding="utf-8")
            os.environ.pop("MAINNET_RPC_URL", None)

            gas_measurer.load_environment_variables(env_path)

            self.assertEqual(os.environ["MAINNET_RPC_URL"], "https://example.com")


if __name__ == "__main__":
    unittest.main()
