# Legacy v1 (reference only)

These files preserve the earlier local file protocol and its migration tools. They are not used by the current AgentRelay v2 daily workflow. For an isolated test, set `AGENT_PAIR_TEST_ROOT` to a new empty temporary directory, set `PYTHONUTF8=1` (including inherited subprocesses), and run `python -X utf8 scripts/test_pair.py` from this directory. The suite uses mock workers and is not a live DSH integration test. Never point the test root at a real project or use legacy initialization on a v2 shared directory.
