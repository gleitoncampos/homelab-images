group "default" { targets = [] }

target "x" {
  context = "images/x"
  contexts = {
    "ubuntu:24.04" = "docker-image://ubuntu:24.04@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  }
}
