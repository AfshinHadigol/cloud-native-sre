{{- define "generic-application.name" -}}
{{- required "application.name is required" .Values.application.name | trunc 53 | trimSuffix "-" -}}
{{- end -}}

{{- define "generic-application.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "generic-application.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "generic-application.labels" -}}
app.kubernetes.io/name: {{ include "generic-application.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
{{- end -}}

{{- define "generic-application.selectorLabels" -}}
app.kubernetes.io/name: {{ include "generic-application.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "generic-application.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "generic-application.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- required "serviceAccount.name is required when serviceAccount.create=false" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}

{{- define "generic-application.runtimeSecretName" -}}
{{- default (printf "%s-config" (include "generic-application.fullname" .)) .Values.runtimeSecret.name -}}
{{- end -}}

{{- define "generic-application.image" -}}
{{- if not (regexMatch "^sha256:[0-9a-fA-F]{64}$" .Values.image.digest) -}}
{{- fail "image.digest must be an immutable sha256 digest" -}}
{{- end -}}
{{- printf "%s@%s" (required "image.repository is required" .Values.image.repository) .Values.image.digest -}}
{{- end -}}

{{- define "generic-application.requireMonitoringAPI" -}}
{{- $api := index . 0 -}}
{{- $root := index . 1 -}}
{{- if not ($root.Capabilities.APIVersions.Has $api) -}}
{{- fail (printf "required monitoring API is unavailable: %s" $api) -}}
{{- end -}}
{{- end -}}
