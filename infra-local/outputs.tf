output "app_url" {
  description = "Base URL of the API on this laptop"
  value       = "http://127.0.0.1:${docker_container.api.ports[0].external}"
}

output "network" {
  value = docker_network.lab.name
}
