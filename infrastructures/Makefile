SHELL := /bin/bash
.DEFAULT_GOAL := terraform-validate

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
TF_DIR := $(ROOT)/terraform
TFVARS := $(ROOT)/.runtime/stage/stage.tfvars
PLAN := $(ROOT)/.runtime/stage/plans/stage.tfplan
PLAN_TEXT := $(ROOT)/.runtime/stage/plans/stage-plan.txt
OUTPUTS := $(ROOT)/.runtime/stage/verification/terraform-outputs.json
RUNTIME_ENV := $(ROOT)/.runtime/stage/terraform.env
NO_DRIFT_PLAN := $(ROOT)/.runtime/stage/final-no-drift.tfplan
ANSIBLE_DIR := $(ROOT)/ansible
ANSIBLE_CONFIG_FILE := $(ANSIBLE_DIR)/ansible.cfg
ANSIBLE_INVENTORY := $(ANSIBLE_DIR)/inventories/stage/hosts.ini
HELM_VERSION := v4.1.3
HELM_LINUX_AMD64_SHA256 := 02ce9722d541238f81459938b84cf47df2fdf1187493b4bfb2346754d82a4700
HELM_RUNTIME := $(ROOT)/.runtime/tools/helm-$(HELM_VERSION)
HELM_DOWNLOAD := $(ROOT)/.runtime/tools/helm-download-$(HELM_VERSION)
HELM := $(HELM_RUNTIME)/helm
HELM_CHART := $(ROOT)/platform/helm/generic-application
HELM_TESTS := $(HELM_CHART)/tests
HELM_TEST_OUTPUT := $(ROOT)/.runtime/stage/generic-chart-tests
HELM_PACKAGE_DIR := $(ROOT)/.runtime/stage/helm-packages
HELM_PACKAGE := $(HELM_PACKAGE_DIR)/generic-application-0.1.3.tgz
HELM_SOURCE_TIMESTAMP := 2000-01-01 UTC
HELM_REGISTRY ?=
HELM_CHART_NAMESPACE ?= portfolio/charts
GITLAB_CA_SOURCE ?=
HELM_CHART_REF := oci://$(HELM_REGISTRY)/$(HELM_CHART_NAMESPACE)/generic-application
HELM_REGISTRY_CONFIG := $(ROOT)/.runtime/stage/app-delivery/helm-registry-config.json
HELM_READER_CONFIG := $(ROOT)/.runtime/stage/app-delivery/helm-reader-registry-config.json
HELM_READER_USERNAME := $(ROOT)/.runtime/stage/app-delivery/helm-reader.username
HELM_READER_TOKEN := $(ROOT)/.runtime/stage/app-delivery/helm-reader.token
GITLAB_CA := $(ROOT)/.runtime/stage/app-delivery/gitlab-ca.crt
APP_DEPLOYER_KUBECONFIG := $(ROOT)/.runtime/stage/app-deployer-kubeconfig

.PHONY: secrets terraform-init terraform-validate terraform-plan terraform-apply terraform-output terraform-all ansible-inventory ansible-preflight ansible-prepare k3s-install k3s-verify k3s monitoring-preflight monitoring-install monitoring-verify monitoring postgresql-preflight cloudnativepg-install postgresql-cluster postgresql-verify postgresql postgresql-databases postgresql-recovery-test postgresql-backup-restore-test helm-tool gitlab-ca helm-lint helm-template helm-test helm-package helm-publish helm-verify-published app-delivery-provision app-database-secrets-publish app-delivery-verify

secrets:
	@echo "$(ROOT)/scripts/materialize-stage-secrets.sh"
	@$(ROOT)/scripts/materialize-stage-secrets.sh

terraform-init: secrets
	@echo "terraform -chdir=$(TF_DIR) init -input=false"
	@source $(RUNTIME_ENV) && terraform -chdir=$(TF_DIR) init -input=false

terraform-validate:
	@echo "terraform -chdir=$(TF_DIR) fmt -check -recursive"
	@terraform -chdir=$(TF_DIR) fmt -check -recursive
	@echo "terraform -chdir=$(TF_DIR) validate"
	@terraform -chdir=$(TF_DIR) validate

terraform-plan: secrets
	@echo "terraform -chdir=$(TF_DIR) plan -input=false -var-file=$(TFVARS) -out=$(PLAN)"
	@umask 077; source $(RUNTIME_ENV) && terraform -chdir=$(TF_DIR) plan -input=false -var-file=$(TFVARS) -out=$(PLAN)
	@echo "terraform -chdir=$(TF_DIR) show -no-color $(PLAN) > $(PLAN_TEXT)"
	@umask 077; source $(RUNTIME_ENV) && terraform -chdir=$(TF_DIR) show -no-color $(PLAN) > $(PLAN_TEXT)

terraform-apply: secrets
	@echo "terraform -chdir=$(TF_DIR) apply -input=false $(PLAN)"
	@umask 077; source $(RUNTIME_ENV) && terraform -chdir=$(TF_DIR) apply -input=false $(PLAN)

terraform-output: secrets
	@install -d -m 0700 $(dir $(OUTPUTS))
	@echo "terraform -chdir=$(TF_DIR) output -json > $(OUTPUTS)"
	@umask 077; source $(RUNTIME_ENV) && terraform -chdir=$(TF_DIR) output -json > $(OUTPUTS)

terraform-all: terraform-init terraform-validate terraform-plan
	@printf 'Apply the exact reviewed saved Stage plan? Type yes: '; read -r answer; test "$$answer" = yes
	@$(MAKE) terraform-apply
	@$(MAKE) terraform-output
	@echo "terraform -chdir=$(TF_DIR) plan -input=false -detailed-exitcode -var-file=$(TFVARS) -out=$(NO_DRIFT_PLAN)"
	@umask 077; source $(RUNTIME_ENV) && terraform -chdir=$(TF_DIR) plan -input=false -detailed-exitcode -var-file=$(TFVARS) -out=$(NO_DRIFT_PLAN); rc=$$?; test $$rc -eq 0

ansible-inventory: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-inventory -i $(ANSIBLE_INVENTORY) --graph"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-inventory -i $(ANSIBLE_INVENTORY) --graph

ansible-preflight: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/00-platform-preflight.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/00-platform-preflight.yml

ansible-prepare: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/01-prepare-nodes.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/01-prepare-nodes.yml

k3s-install: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/02-install-k3s.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/02-install-k3s.yml

k3s-verify: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/03-verify-k3s.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/03-verify-k3s.yml

k3s:
	@$(MAKE) ansible-inventory
	@$(MAKE) ansible-preflight
	@$(MAKE) ansible-prepare
	@$(MAKE) k3s-install
	@$(MAKE) k3s-verify

monitoring-preflight: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/10-monitoring-preflight.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/10-monitoring-preflight.yml

monitoring-install: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/11-install-monitoring.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/11-install-monitoring.yml

monitoring-verify: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/12-verify-monitoring.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/12-verify-monitoring.yml

monitoring:
	@$(MAKE) ansible-inventory
	@$(MAKE) monitoring-preflight
	@$(MAKE) monitoring-install
	@$(MAKE) monitoring-verify

postgresql-preflight: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/20-postgresql-preflight.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/20-postgresql-preflight.yml

cloudnativepg-install: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/21-install-cloudnativepg.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/21-install-cloudnativepg.yml

postgresql-cluster: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/22-deploy-postgresql-cluster.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/22-deploy-postgresql-cluster.yml

postgresql-verify: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/23-verify-postgresql.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/23-verify-postgresql.yml

postgresql:
	@$(MAKE) ansible-inventory
	@$(MAKE) postgresql-preflight
	@$(MAKE) cloudnativepg-install
	@$(MAKE) postgresql-cluster
	@$(MAKE) postgresql-verify

postgresql-databases: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/30-provision-postgresql-databases.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/30-provision-postgresql-databases.yml

postgresql-recovery-test: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/24-test-postgresql-recovery.yml -e postgresql_test_mode=recovery"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/24-test-postgresql-recovery.yml -e postgresql_test_mode=recovery

postgresql-backup-restore-test: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/24-test-postgresql-recovery.yml -e postgresql_test_mode=backup"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/24-test-postgresql-recovery.yml -e postgresql_test_mode=backup

helm-tool:
	@echo "mkdir -p $(HELM_RUNTIME) $(HELM_DOWNLOAD)"
	@mkdir -p $(HELM_RUNTIME) $(HELM_DOWNLOAD)
	@echo "curl -fsSL https://get.helm.sh/helm-$(HELM_VERSION)-linux-amd64.tar.gz -o $(HELM_DOWNLOAD)/helm.tgz"
	@curl -fsSL https://get.helm.sh/helm-$(HELM_VERSION)-linux-amd64.tar.gz -o $(HELM_DOWNLOAD)/helm.tgz
	@echo "printf '$(HELM_LINUX_AMD64_SHA256)  $(HELM_DOWNLOAD)/helm.tgz' | sha256sum -c -"
	@printf '%s  %s\n' $(HELM_LINUX_AMD64_SHA256) $(HELM_DOWNLOAD)/helm.tgz | sha256sum -c -
	@echo "tar -xzf $(HELM_DOWNLOAD)/helm.tgz -C $(HELM_DOWNLOAD)"
	@tar -xzf $(HELM_DOWNLOAD)/helm.tgz -C $(HELM_DOWNLOAD)
	@echo "install -m 0755 $(HELM_DOWNLOAD)/linux-amd64/helm $(HELM)"
	@install -m 0755 $(HELM_DOWNLOAD)/linux-amd64/helm $(HELM)

gitlab-ca:
	@echo "mkdir -p $(dir $(GITLAB_CA))"
	@mkdir -p $(dir $(GITLAB_CA))
	@test -n "$(HELM_REGISTRY)" && test -r "$(GITLAB_CA_SOURCE)"
	@install -m 0644 "$(GITLAB_CA_SOURCE)" "$(GITLAB_CA)"

helm-lint: helm-tool
	@echo "$(HELM) lint $(HELM_CHART) -f $(HELM_TESTS)/values-clusterip.yaml"
	@$(HELM) lint $(HELM_CHART) -f $(HELM_TESTS)/values-clusterip.yaml

helm-template: helm-tool
	@echo "mkdir -p $(HELM_TEST_OUTPUT)"
	@mkdir -p $(HELM_TEST_OUTPUT)
	@echo "$(HELM) template handoff $(HELM_CHART) -f $(HELM_TESTS)/values-nodeport.yaml -f $(HELM_TESTS)/values-existing-secrets.yaml -f $(HELM_TESTS)/values-monitoring.yaml --api-versions monitoring.coreos.com/v1/ServiceMonitor --api-versions monitoring.coreos.com/v1/PrometheusRule > $(HELM_TEST_OUTPUT)/complete-handoff.yaml"
	@$(HELM) template handoff $(HELM_CHART) -f $(HELM_TESTS)/values-nodeport.yaml -f $(HELM_TESTS)/values-existing-secrets.yaml -f $(HELM_TESTS)/values-monitoring.yaml --api-versions monitoring.coreos.com/v1/ServiceMonitor --api-versions monitoring.coreos.com/v1/PrometheusRule > $(HELM_TEST_OUTPUT)/complete-handoff.yaml

helm-test: helm-tool
	@echo "HELM_BIN=$(HELM) $(HELM_TESTS)/validate.sh $(HELM_CHART) $(HELM_TEST_OUTPUT)"
	@HELM_BIN=$(HELM) $(HELM_TESTS)/validate.sh $(HELM_CHART) $(HELM_TEST_OUTPUT)

helm-package: helm-test
	@echo "find $(HELM_CHART) -type f -exec touch -d '$(HELM_SOURCE_TIMESTAMP)' {} +"
	@find $(HELM_CHART) -type f -exec touch -d '$(HELM_SOURCE_TIMESTAMP)' {} +
	@echo "mkdir -p $(HELM_PACKAGE_DIR) $(HELM_PACKAGE_DIR)-verify"
	@mkdir -p $(HELM_PACKAGE_DIR) $(HELM_PACKAGE_DIR)-verify
	@echo "$(HELM) package $(HELM_CHART) --destination $(HELM_PACKAGE_DIR)"
	@$(HELM) package $(HELM_CHART) --destination $(HELM_PACKAGE_DIR)
	@echo "$(HELM) package $(HELM_CHART) --destination $(HELM_PACKAGE_DIR)-verify"
	@$(HELM) package $(HELM_CHART) --destination $(HELM_PACKAGE_DIR)-verify
	@echo "cmp $(HELM_PACKAGE) $(HELM_PACKAGE_DIR)-verify/generic-application-0.1.3.tgz"
	@cmp $(HELM_PACKAGE) $(HELM_PACKAGE_DIR)-verify/generic-application-0.1.3.tgz
	@echo "sha256sum $(HELM_PACKAGE)"
	@sha256sum $(HELM_PACKAGE)

helm-publish: helm-package gitlab-ca
	@echo "test -n \"\$${HELM_PUBLISHER_USER:-}\" && test -r \"\$${HELM_PUBLISHER_PASSWORD_FILE:-}\""
	@test -n "$${HELM_PUBLISHER_USER:-}" && test -r "$${HELM_PUBLISHER_PASSWORD_FILE:-}"
	@echo "cat \$${HELM_PUBLISHER_PASSWORD_FILE} | $(HELM) registry login $(HELM_REGISTRY) --username \$${HELM_PUBLISHER_USER} --password-stdin --ca-file $(GITLAB_CA) --registry-config $(HELM_REGISTRY_CONFIG)"
	@cat "$${HELM_PUBLISHER_PASSWORD_FILE}" | $(HELM) registry login $(HELM_REGISTRY) --username "$${HELM_PUBLISHER_USER}" --password-stdin --ca-file $(GITLAB_CA) --registry-config $(HELM_REGISTRY_CONFIG)
	@echo "pull exact 0.1.3 and compare; push only when the version is absent"
	@mkdir -p $(HELM_PACKAGE_DIR)-existing
	@if $(HELM) pull $(HELM_CHART_REF) --version 0.1.3 --destination $(HELM_PACKAGE_DIR)-existing --ca-file $(GITLAB_CA) --registry-config $(HELM_REGISTRY_CONFIG) >/dev/null 2>&1; then \
		cmp $(HELM_PACKAGE) $(HELM_PACKAGE_DIR)-existing/generic-application-0.1.3.tgz; \
	else \
		$(HELM) push $(HELM_PACKAGE) oci://$(HELM_REGISTRY)/$(HELM_CHART_NAMESPACE) --ca-file $(GITLAB_CA) --registry-config $(HELM_REGISTRY_CONFIG); \
	fi

helm-verify-published: secrets helm-package gitlab-ca
	@echo "cat $(HELM_READER_TOKEN) | $(HELM) registry login $(HELM_REGISTRY) --username <reader> --password-stdin --ca-file $(GITLAB_CA) --registry-config $(HELM_READER_CONFIG)"
	@cat $(HELM_READER_TOKEN) | $(HELM) registry login $(HELM_REGISTRY) --username "$$(cat $(HELM_READER_USERNAME))" --password-stdin --ca-file $(GITLAB_CA) --registry-config $(HELM_READER_CONFIG)
	@echo "$(HELM) pull $(HELM_CHART_REF) --version 0.1.3 --destination $(HELM_PACKAGE_DIR)-published --ca-file $(GITLAB_CA) --registry-config $(HELM_READER_CONFIG)"
	@mkdir -p $(HELM_PACKAGE_DIR)-published
	@$(HELM) pull $(HELM_CHART_REF) --version 0.1.3 --destination $(HELM_PACKAGE_DIR)-published --ca-file $(GITLAB_CA) --registry-config $(HELM_READER_CONFIG)
	@echo "cmp $(HELM_PACKAGE) $(HELM_PACKAGE_DIR)-published/generic-application-0.1.3.tgz"
	@cmp $(HELM_PACKAGE) $(HELM_PACKAGE_DIR)-published/generic-application-0.1.3.tgz

app-delivery-provision: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/40-provision-app-delivery.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/40-provision-app-delivery.yml

app-database-secrets-publish: secrets
	@echo "ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/31-publish-postgresql-app-credentials.yml"
	@ANSIBLE_CONFIG=$(ANSIBLE_CONFIG_FILE) ansible-playbook -i $(ANSIBLE_INVENTORY) $(ANSIBLE_DIR)/playbooks/31-publish-postgresql-app-credentials.yml

app-delivery-verify: secrets
	@echo "kubectl --kubeconfig $(APP_DEPLOYER_KUBECONFIG) auth can-i create deployments.apps -n ip-country-api"
	@test "$$(kubectl --kubeconfig $(APP_DEPLOYER_KUBECONFIG) auth can-i create deployments.apps -n ip-country-api)" = yes
	@echo "kubectl --kubeconfig $(APP_DEPLOYER_KUBECONFIG) auth can-i get nodes"
	@test "$$(kubectl --kubeconfig $(APP_DEPLOYER_KUBECONFIG) auth can-i get nodes 2>/dev/null || true)" = no
	@echo "kubectl --kubeconfig $(ROOT)/.runtime/stage/kubeconfig -n ip-country-api get serviceaccount,role,rolebinding,secret"
	@kubectl --kubeconfig $(ROOT)/.runtime/stage/kubeconfig -n ip-country-api get serviceaccount,role,rolebinding,secret
