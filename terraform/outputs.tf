output "secret_manager_secret_id" {
  description = "Full resource ID of the Secret Manager secret for runtime credentials."
  value       = google_secret_manager_secret.gemini_api_key.id
}

output "agent_runtime_service_account" {
  description = "Service account email assigned to the Cloud Run agent runtime."
  value       = google_service_account.agent_runtime.email
}

output "agent_runtime_uri" {
  description = "Deployed Cloud Run service URI for the synthetic ADK agent."
  value       = google_cloud_run_v2_service.agent_runtime.uri
}
