import os

from hypothesis import settings

# Property tests check the same examples on every local run, as they do in CI, where
# Hypothesis picks its own "ci" profile. Some random patterns make re itself backtrack for
# minutes, so a run should not depend on which ones happen to be drawn. Set
# HYPOTHESIS_PROFILE=explore to draw new examples each run.
settings.register_profile("repeatable", derandomize=True, database=None, deadline=None)
settings.register_profile("explore", deadline=None)
if "CI" not in os.environ:
    settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "repeatable"))
