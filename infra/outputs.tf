output "public_ip" {
  description = "Public IP of the Docker host"
  value       = aws_instance.host.public_ip
}

output "api_url" {
  description = "FastAPI base URL"
  value       = "http://${aws_instance.host.public_ip}:8000"
}

output "streamlit_url" {
  description = "Streamlit dashboard URL"
  value       = "http://${aws_instance.host.public_ip}:8501"
}
