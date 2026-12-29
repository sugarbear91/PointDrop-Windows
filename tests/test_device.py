"""Simulate recoverable CUDA failures without requiring a GPU or PyTorch."""
import unittest
from pointdrop.smart_worker import DeviceRunner


class DeviceTests(unittest.TestCase):
    def test_cpu_pack_and_explicit_cpu(self):
        self.assertEqual(DeviceRunner("auto", lambda:False).info(), {"device":"cpu","fallback":False})
        def forbidden():
            raise AssertionError("CPU mode must not probe CUDA")
        self.assertEqual(DeviceRunner("cpu",forbidden).device,"cpu")

    def test_gpu_available(self):
        runner=DeviceRunner("auto",lambda:True)
        self.assertEqual(runner.run(lambda:runner.device,lambda:self.fail("Unexpected fallback")),"cuda")
        self.assertFalse(runner.fallback)

    def test_probe_failure(self):
        def probe():
            raise RuntimeError("Driver unavailable")
        self.assertEqual(DeviceRunner("auto",probe).info(),{"device":"cpu","fallback":True})

    def test_cuda_failure_retries_once_and_stays_cpu(self):
        runner=DeviceRunner("auto",lambda:True)
        attempts=[]
        resets=[]
        def operation():
            attempts.append(runner.device)
            if runner.device == "cuda":
                raise RuntimeError("Simulated CUDA out of memory")
            return "finished"
        self.assertEqual(runner.run(operation,lambda:resets.append("cleared")),"finished")
        self.assertEqual(attempts,["cuda","cpu"])
        self.assertEqual(resets,["cleared"])
        self.assertEqual(runner.info(),{"device":"cpu","fallback":True})
        self.assertEqual(runner.run(operation,lambda:self.fail("Must not reset again")),"finished")

    def test_cpu_error_is_propagated(self):
        runner=DeviceRunner("auto",lambda:True)
        attempts=[]
        def operation():
            attempts.append(runner.device)
            raise RuntimeError("failure")
        with self.assertRaises(RuntimeError):
            runner.run(operation,lambda:None)
        self.assertEqual(attempts,["cuda","cpu"])

    def test_validation_error_does_not_trigger_fallback(self):
        runner=DeviceRunner("auto",lambda:True)
        def operation():
            raise ValueError("invalid input")
        with self.assertRaises(ValueError):
            runner.run(operation,lambda:self.fail("Invalid input is not a GPU error"))
        self.assertEqual(runner.device,"cuda")
