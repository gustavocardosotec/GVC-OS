# GVC OS - bashrc mínimo
case $- in *i*) ;; *) return ;; esac
PS1='\[\e[1;38;5;214m\]\u@\h\[\e[0m\] \w \$ '
alias ls='ls --color=auto'
alias ll='ls -lah'
