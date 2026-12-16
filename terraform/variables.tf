variable "project_id" {
  description = "Google Cloud project ID for deploying the synthetic ADK agent runtime."
  type        = string
}

variable "region" {
  description = "Google Cloud region for Cloud Run and Secret Manager resources."
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Cloud Run service name for the synthetic IT triage agent."
  type        = string
  default     = "synthetic-it-triage-agent"
}

variable "container_image" {
  description = "Container image URI built for the ADK agent runtime."
  type        = string
  default     = "us-central1-docker.pkg.dev/example-project/agents/synthetic-it-triage-agent:latest"
}

variable "api_key_secret_id" {
  description = "Secret Manager secret ID holding the runtime Gemini API key."
  type        = string
  default     = "synthetic-agent-gemini-api-key"
}
