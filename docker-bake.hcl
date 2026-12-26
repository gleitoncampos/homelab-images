group "default" {
  targets = []
}

target "orca" {
  context   = "images/orca"
  platforms = ["linux/amd64"]
}
