"""All tunable settings in one place. No secrets in this file."""
import os

API = "https://api.runpod.io/v2"
NAME_PREFIX = "gdino-pipeline"          # every pod we create starts with this; we only ever touch these

# --- GPU choice ---------------------------------------------------------------------
# Tiers unlock over time. A tier joins the search once the launcher has been looking for
# 'after_minutes'; earlier tiers stay in the search. GPUs are always tried in list order,
# so a cheap GPU still wins whenever it is free, even after the expensive tier has unlocked.
ESCALATE_AFTER_MINUTES = int(os.environ.get("ESCALATE_AFTER_MINUTES") or "60")
GPU_TIERS = [
    {"after_minutes": 0, "gpus": [
        "NVIDIA RTX A4500",
        "NVIDIA RTX A5000",
        "NVIDIA RTX A4000",
    ]},
    {"after_minutes": ESCALATE_AFTER_MINUTES, "gpus": [
        "NVIDIA RTX A6000",
    ]},
]
GPU_PREFERENCE = [g for t in GPU_TIERS for g in t["gpus"]]   # every GPU we may use, cheapest first
MIN_CUDA_VERSION = "12.1"               # host driver must support at least this

# --- Pod shape ----------------------------------------------------------------------
# CUDA 12.1 "devel" image (has nvcc, needed to compile GroundingDINO), Python 3.10.
# requirements.txt installs PyTorch 2.5.1+cu121 over the image's own PyTorch, so the image's torch version does not matter.
# No runpod/pytorch 2.5.1 + cuda12.1 tag exists on Docker Hub: check the tag exists before changing this.
IMAGE = os.environ.get("POD_IMAGE", "runpod/pytorch:2.2.0-py3.10-cuda12.1.1-devel-ubuntu22.04")
CONTAINER_DISK_GB = int(os.environ.get("CONTAINER_DISK_GB", "50"))
VOLUME_DISK_GB = int(os.environ.get("VOLUME_DISK_GB", "50"))
MOUNT_PATH = "/workspace"

# --- Launching ----------------------------------------------------------------------
LAUNCH_RETRY_SECONDS = 180              # wait between "is a GPU free?" attempts
LAUNCH_GIVE_UP_MINUTES = int(os.environ.get("LAUNCH_GIVE_UP_MINUTES", "180"))

# --- Watching (all in minutes unless noted) -----------------------------------------
STUCK_QUIET_MINUTES = 90                # no new log line for this long -> alert (never kills)
STUCK_REALERT_MINUTES = 120             # repeat the stuck alert at most this often
DONE_GRACE_MINUTES = 15                 # after a clean finish, wait this long, then delete the pod
FAILED_KEEP_MINUTES = 30                # after a failure, keep the pod this long for inspection
START_TIMEOUT_MINUTES = 30              # pod not RUNNING after this long -> alert
LONG_RUNNING_HOURS = 6                  # reminder only (never kills)
LONG_RUNNING_REALERT_MINUTES = 180
