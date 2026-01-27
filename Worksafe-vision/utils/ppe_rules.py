from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PPEPolicy:
    # PPE items we'd like to support.
    # Note: the model must actually contain these class names to detect them.
    required: tuple[str, ...]
    optional: tuple[str, ...] = ()


# Canonical keys we use in logic. These are intentionally lowercase.
DEFAULT_PPE_POLICY = PPEPolicy(
    required=(
        "hardhat",
        "safety vest",
        "mask",
        "gloves",
        "boots",
        "goggles",
        "harness",
    ),
    optional=(
        "ear protection",
    ),
)


# Common aliases you might use in the dataset/model names.
# The detector will normalize model labels through this mapping.
LABEL_ALIASES: dict[str, str] = {
    "helmet": "hardhat",
    "hard hat": "hardhat",
    "safety_helmet": "hardhat",
    "face mask": "mask",
    "respirator": "mask",
    "face_mask": "mask",
    "safety gloves": "gloves",
    "glove": "gloves",
    "safety boots": "boots",
    "boot": "boots",
    "eye protection": "goggles",
    "goggles / eye protection": "goggles",
    "earmuffs": "ear protection",
    "earplugs": "ear protection",
}


def normalize_label(label: str) -> str:
    key = label.strip().lower()
    return LABEL_ALIASES.get(key, key)


def supported_policy(model_class_names: set[str], policy: PPEPolicy = DEFAULT_PPE_POLICY) -> PPEPolicy:
    """Filter the desired policy to only include items the current YOLO model can detect.

    This prevents falsely flagging gloves/boots/etc as "missing" when your trained model
    doesn't include those classes.
    """
    required = tuple([p for p in policy.required if p in model_class_names])
    optional = tuple([p for p in policy.optional if p in model_class_names])
    return PPEPolicy(required=required, optional=optional)
