FROM python:3.12.16-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv/mcp
COPY mcp_bonus/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY --chown=10001:10001 mcp_bonus/server.py mcp_bonus/agent.py mcp_bonus/agent_web.py ./mcp_bonus/
USER 10001:10001
EXPOSE 18800
CMD ["python", "-m", "mcp_bonus.server", "--compose-demo"]
