# Policorp Linux Welcome


![Policorp Welcome](data/img/policorp-welcome.png)


O **Policorp Linux Welcome** é uma aplicação de boas-vindas desenvolvida para orientar novos utilizadores no seu primeiro login no sistema Policorp Linux. A aplicação fornece acesso rápido a recursos úteis, configurações do sistema, manuais e ferramentas de recuperação.


## Funcionalidades
* **Detecção de Ambiente:** Ajusta automaticamente o conteúdo dependendo se o sistema está a correr em modo *Live* ou instalado.
* **Temas:** Suporte a temas Claro e Escuro, detectados automaticamente através das configurações do GNOME (`org.gnome.desktop.interface`).
* **Informações do Sistema:** Exibe detalhes sobre o hardware, distribuição e estado da bateria.
* **Ferramentas:** Links rápidos para configuração de utilizadores, backups e recuperação do sistema.


## Mantenedor
* **Edson Drosdeck** <edson.drosdeck@policorp.com.br>
* **Website:** [www.policorp.com.br](https://www.policorp.com.br)

## Instalação e Dependências
As dependências necessárias para a execução do projeto estão listadas no ficheiro de controlo Debian.


### Dependências de Execução
gir1.2-adw-1
gir1.2-gtk-4.0
lsb-release
pciutils
pkexec
passwd
procps
python3
python3-gi
sed
sudo
util-linux
whois


# Instalação para Desenvolvimento
- 1. Instalar dependências do sistema

```
sudo apt install gir1.2-adw-1 gir1.2-gtk-4.0 lsb-release pciutils pkexec passwd procps python3 python3-gi sed sudo util-linux whois
```

- 2. Clonar o repositório

```
git clone [https://github.com/policorp-dev/policorp-welcome.git](https://github.com/policorp-dev/policorp-welcome.git)
cd policorp-welcome
```

- 3. Executar a aplicação atual pelo inicializador

```
./policorp-linux-welcome
```

O inicializador configura o locale a partir do ambiente da sessão antes de importar a aplicação. Para testar com outro idioma, defina `LANG` ao iniciar, por exemplo `LANG=pt_BR.UTF-8 ./policorp-linux-welcome`; `LC_ALL` e `LC_MESSAGES` mantêm a precedência padrão do sistema, e `LANGUAGE` continua disponível para gettext. A seleção do locale não cria traduções: os catálogos gettext ainda precisam ser implementados para que os textos sejam traduzidos.

# Criação do pacote

- 1. Instale as depências necessárias

```
sudo apt update
sudo apt install build-essential debhelper devscripts
```

- 2. Crie o pacote .deb

```
debuild -uc -us
```

O pacote `.deb` será gerado no diretório pai do checkout.

# Licença
- Este projeto é software livre; pode redistribuí-lo e/ou modificá-lo sob os termos da GNU General Public License (GPL) versão 2 ou superior.
- Consulte o ficheiro debian/copyright incluído neste repositório para mais detalhes.