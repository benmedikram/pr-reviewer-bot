import os

# The guard tests must never send events to Langfuse.
os.environ["REVIEWER_TRACE_DISABLED"] = "1"