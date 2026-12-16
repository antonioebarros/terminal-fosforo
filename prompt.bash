# Apenas nas sessões interativas do Terminal Fósforo.
if [[ -r ~/.bashrc ]]; then
    source ~/.bashrc
fi
PS1='\[\e[96m\]\w  \[\e[93m\]\$  \[\e[0m\]'

# Separe blocos sem inserir linhas na saída dos comandos ou no primeiro prompt.
__fosforo_separar_blocos() {
    local resultado=$?
    if [[ ${__fosforo_primeiro_prompt} == sim ]]; then
        __fosforo_primeiro_prompt=nao
    else
        printf '\n'
    fi
    return "$resultado"
}
__fosforo_primeiro_prompt=sim
PROMPT_COMMAND+=(__fosforo_separar_blocos)
