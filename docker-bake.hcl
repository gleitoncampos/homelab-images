group "default" {
  targets = []
}

target "orca" {
  context   = "images/orca"
  platforms = ["linux/amd64"]
}

target "hermes" {
  context   = "images/hermes"
  platforms = ["linux/amd64"]
}

# Construída do fork: o mesmo SHA do contexto_git no image.yaml.
target "muse4ai" {
  context    = "https://github.com/gleitoncampos/muse4ai.git#dfcca61c49b54784ff64a0216cc5d014a2b21ae7"
  dockerfile = "docker/Dockerfile"
  platforms  = ["linux/amd64"]
}
