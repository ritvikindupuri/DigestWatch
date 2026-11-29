## 127.0.0.1:5055/demo/app:1.0.0: pin to the baseline digest
```yaml
# Pin by digest so a moved tag cannot change what you run
image: 127.0.0.1:5055/demo/app@sha256:d17d881d1d60b33ffe921f31c31a602026763b5415c29d58de871ece048d5dbd
# Dockerfile:  FROM 127.0.0.1:5055/demo/app@sha256:d17d881d1d60b33ffe921f31c31a602026763b5415c29d58de871ece048d5dbd
```

## 127.0.0.1:5055/demo/app: refuse unsigned images in the cluster
```yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: require-signed-images
spec:
  validationFailureAction: Enforce
  webhookTimeoutSeconds: 30
  rules:
    - name: verify-image-signature
      match:
        any:
          - resources:
              kinds: [Pod]
      verifyImages:
        - imageReferences: ["127.0.0.1:5055/demo/app*"]
          mutateDigest: true
          required: true
          attestors:
            - entries:
                - keys:
                    publicKeys: |-
                      <paste cosign.pub contents>
```

## 127.0.0.1:5055/demo/app:latest: pin to the baseline digest
```yaml
# Pin by digest so a moved tag cannot change what you run
image: 127.0.0.1:5055/demo/app@sha256:d17d881d1d60b33ffe921f31c31a602026763b5415c29d58de871ece048d5dbd
# Dockerfile:  FROM 127.0.0.1:5055/demo/app@sha256:d17d881d1d60b33ffe921f31c31a602026763b5415c29d58de871ece048d5dbd
```
