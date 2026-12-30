# Continuous integration

One GitHub Actions workflow, `.github/workflows/ci.yml`. It runs on pushes to `main`, every pull request, and manual dispatch.

| Job | What it does |
| --- | --- |
| `backend` | Install `requirements.txt` and run `pytest -m "not integration"` |
| `frontend` | `npm ci` and `npm run build` in `frontend/` |
| `terraform` | `terraform fmt -check`, `init -backend=false`, and `validate` in `infra/` |
| `trivy` | Filesystem vulnerability scan. Fails on fixable HIGH or CRITICAL findings |
| `sonarqube` | Coverage plus a SonarQube scan and quality gate, when `SONAR_TOKEN` and `SONAR_HOST_URL` are set |

The Terraform job does not create AWS resources. The SonarQube job is skipped when those two secrets are missing, so the rest of CI still runs.

## Apply the server

From `infra/`, copy `terraform.tfvars.example` to `terraform.tfvars`, set `ssh_cidr` to your IP, then:

```bash
terraform init
terraform apply
```

That creates one EC2 instance in the default VPC (Ubuntu 24.04, Docker and Compose installed) and opens SSH, the API on port 8000, and Streamlit on port 8501.
