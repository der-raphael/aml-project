# AML Project Instructions

## Project objective

Build and comparatively evaluate a traffic sign detection and classification pipeline using street-level imagery, YOLO, and ResNet18. This is an academic Advanced Machine Learning project with a total time budget of 75 hours.

The scientific investigation concerns geographic classification from street-level imagery and the contribution of traffic sign information. Distinguish genuine geographic context from acquisition-related shortcuts when interpreting results.

## Current work package

WP1 – Data acquisition and feasibility (12 hours).

Establish a reliable, reproducible data foundation. Start with a pilot dataset of 100–200 street images. Do not download thousands of images or train neural networks until dataset feasibility has been assessed.

## Development environment

- Operating system: Windows
- Python: 3.12
- Editor: Visual Studio Code
- Version control: Git and GitHub
- Training GPU: NVIDIA RTX 3060
- Project environment: `.venv`
- Code and documentation: English

## Development principles

- Prefer simple, reproducible, maintainable solutions.
- Use `pathlib` and relative paths; do not hardcode machine-specific paths.
- Use type hints and clear names where useful.
- Validate images and annotations before processing.
- Record configuration and random seeds where relevant.
- Plan data splits to prevent leakage between related images.
- Investigate contributor and capture-sequence identifiers before splitting data; use contributor-disjoint evaluation to test for acquisition-related shortcuts.
- Evaluate the methodological implications of image masking in both training and testing, including whether the masking procedure itself introduces shortcuts.
- Define and document a minimum usable traffic sign crop size before conducting experiments.
- Never invent dataset details, annotations, or results.

## Working rules

- Work only on the task requested.
- Explain the approach before substantial changes.
- Ask before downloading large datasets, starting model training, or changing the scientific methodology.
- Do not commit or push changes without explicit approval.
- Report assumptions, errors, limitations, and how changes were checked.
- Do not install dependencies unless asked.

## Data and Git

Do not commit virtual environments, datasets, image crops, model weights, secrets, or temporary files. Commit source code, configuration, documentation, and appropriate lightweight results.
