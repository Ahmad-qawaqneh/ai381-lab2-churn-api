# Lab 4, local path: your Lab 3 service, described as code, running on your own Docker.
# The network is done for you as a worked example. Fill in every TODO,
# then run: terraform fmt, terraform validate, terraform plan.
# Provider docs: https://registry.terraform.io/providers/kreuzwerker/docker/latest/docs

locals {
  # Every resource gets these labels (course rule: owner, course and lab on everything).
  labels = {
    owner  = var.owner
    course = "AI381"
    lab    = "lab4"
  }
}

# Worked example: one resource, named from a variable, labelled.
resource "docker_network" "lab" {
  name = "net-${var.prefix}"

  dynamic "labels" {
    for_each = local.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}

resource "docker_image" "api" {
  name         = "${var.image}:${var.image_tag}"
  keep_locally = true
}

resource "docker_container" "api" {
  name        = "api-${var.prefix}"
  image       = docker_image.api.image_id
  restart     = "unless-stopped"
  memory      = var.memory_mb
  memory_swap = var.memory_mb
  wait        = true

  ports {
    ip       = "127.0.0.1"
    internal = var.container_port
    external = var.host_port
  }

  networks_advanced {
    name = docker_network.lab.name
  }

  healthcheck {
    test         = ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${var.container_port}${var.health_path}', timeout=3)"]
    interval     = "5s"
    timeout      = "4s"
    start_period = "15s"
    retries      = 6
  }

  dynamic "labels" {
    for_each = local.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}
