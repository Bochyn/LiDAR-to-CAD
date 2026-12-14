FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

LABEL org.opencontainers.image.title="LiDAR to CAD" \
      org.opencontainers.image.description="Inspect an interior point cloud and generate an offline 3D room review." \
      org.opencontainers.image.source="https://github.com/Bochyn/lidar-to-cad" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /opt/lidar-to-cad
COPY --chown=65532:65532 SKILL.md LICENSE ./
COPY --chown=65532:65532 agents/openai.yaml agents/
COPY --chown=65532:65532 scripts/ scripts/
COPY --chown=65532:65532 references/ references/
COPY --chown=65532:65532 docs/ docs/
COPY --chown=65532:65532 examples/ examples/

USER 65532:65532
ENTRYPOINT ["python3", "-B"]
CMD ["scripts/room_tool.py", "--help"]
