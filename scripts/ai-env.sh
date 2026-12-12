# Switch THIS terminal to the AI tools' read-only logins (Kubernetes + Azure).
# Usage: source scripts/ai-env.sh      Undo: close the terminal
[ -f "$HOME/.kube/ai-reader.config" ] || echo "Run ./scripts/ai-kubeconfig.sh first (in a normal terminal)"
export KUBECONFIG="$HOME/.kube/ai-reader.config"
export AZURE_CONFIG_DIR="$HOME/.azure-ai"
export PS1="(ai-readonly) $PS1"
echo "This terminal now uses the AI tools' read-only logins (Kubernetes + Azure)."
