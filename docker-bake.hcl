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
