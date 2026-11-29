# Sanitized build output extracts

Both runs used Docker CLI/BuildKit with the commands in [validation](validation.md), a unique tag, and an allowlisted archived context. The completed BuildKit logs and resulting image inspection establish that both builds produced images; the original piped shell sessions' numeric exit statuses were not retained and cannot be independently reported. The following are verbatim final excerpts, with no credentials or personal paths:

```text
#13 exporting manifest list sha256:dfb9b044646fa6043e07bf52a2a1d0e5d1cc659b776f1ef5853265a6c9366f39 0.0s done
#13 naming to docker.io/library/campus-phase05-61e1e057fe99:standard done
#13 unpacking to docker.io/library/campus-phase05-61e1e057fe99:standard 0.7s done
#13 DONE 3.3s
1 warning found (use docker --debug to expand):
 - InvalidDefaultArgInFrom: Default value for ARG ${BASE_IMAGE} results in empty or invalid base image name (line 2)
```

```text
#12 exporting manifest list sha256:f7a623c76a76721197df7224d79215db03c9da6aad0f1cd77a54e9e73929c425 0.0s done
#12 naming to docker.io/library/campus-phase05-61e1e057fe99:slim done
#12 unpacking to docker.io/library/campus-phase05-61e1e057fe99:slim 0.6s done
#12 DONE 3.3s
1 warning found (use docker --debug to expand):
 - InvalidDefaultArgInFrom: Default value for ARG ${BASE_IMAGE} results in empty or invalid base image name (line 2)
```

The `BASE_IMAGE` build argument was supplied in both builds; its intentionally empty default triggers this Dockerfile lint warning. Step durations above are not comparable build-time trials.
