
const usernameElement = document.getElementById("username");
const messageElement = document.getElementById("message");
const logoutButton = document.getElementById("logout");

const campoArquivos = document.getElementById("campo-arquivos");

const listaArquivosConsentimento = document.getElementById(
    "lista-arquivos-consentimento"
);

const mensagemArquivosConsentimento = document.getElementById(
    "mensagem-arquivos-consentimento"
);
const tabelaConsentimentos = document.getElementById(
    "lista-consentimentos"
);

const mensagemConsentimentos = document.getElementById(
    "mensagem-consentimentos"
);


async function carregarPaciente() {
    try {
        const resposta = await fetch("/auth/me", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (resposta.status === 401) {
            window.location.replace("/login");
            return;
        }

        if (!resposta.ok) {
            throw new Error("Falha ao consultar sessão.");
        }

        const usuario = await resposta.json();

        const ehPaciente = (
            usuario.entity_type === "person" &&
            usuario.roles.includes("patient")
        );

        const ehProfissional = (
            usuario.entity_type === "person" &&
            usuario.roles.includes("professional")
        );

        // Verificar o papel antes de mostrar o painel.
        if (!ehPaciente) {
            window.location.replace("/login");
            return;
        }

        // Apresentar o nome do usuário autenticado.
        document.getElementById("username").textContent =
            usuario.username;

        // Exibir a navegação somente para usuários
        // que também possuem o papel profissional.
        document.getElementById(
            "link-painel-profissional"
        ).hidden = !ehProfissional;

        // Liberar a apresentação do painel.
        document.getElementById(
            "painel-principal"
        ).hidden = false;

        await Promise.all([
            carregarConsentimentos(),
            carregarDestinatarios(),
            carregarDocumentos(),
            carregarArquivosParaConsentimento()
        ]);

    } catch (erro) {
        console.error("Falha ao carregar paciente:", erro);

        const mensagem = document.getElementById("message");

        if (mensagem) {
            mensagem.textContent =
                "Não foi possível carregar os dados do usuário.";
        }
    }
}

logoutButton.addEventListener(
    "click",
    async () => {
        logoutButton.disabled = true;

        try {
            // 1. Obter o token CSRF.
            const respostaCsrf = await fetch("/auth/csrf", {
                credentials: "same-origin",
                cache: "no-store"
            });

            if (!respostaCsrf.ok) {
                throw new Error("Falha ao obter token CSRF.");
            }

            const { csrf_token } = await respostaCsrf.json();

            // 2. Encerrar a sessão com o token CSRF.
            const resposta = await fetch("/auth/logout", {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "X-CSRF-Token": csrf_token
                }
            });

            if (!resposta.ok) {
                throw new Error("Falha ao encerrar sessão.");
            }

            // 3. Voltar para o login.
            window.location.replace("/login");

        } catch (erro) {
            console.error("Erro ao encerrar sessão:", erro);
            logoutButton.disabled = false;
        }
    }
);


function descreverTipo(consentimento) {
    const tipos = {
        HISTORICO_COMPLETO: "Histórico completo",
        CATEGORIA: "Por categoria",
        ARQUIVOS_ESPECIFICOS: "Arquivos específicos"
    };

    let descricao =
        tipos[consentimento.consent_type] || "Desconhecido";

    if (consentimento.category) {
        descricao += ` — ${consentimento.category}`;
    }

    if (consentimento.consent_type === "ARQUIVOS_ESPECIFICOS") {
        descricao += ` (${consentimento.file_count} arquivo(s))`;
    }

    return descricao;
}

function descreverSituacao(consentimento) {
    if (!consentimento.active) {
        return "Revogado";
    }

    if (!consentimento.valid) {
        return "Expirado";
    }

    return "Ativo";
}

function criarCelula(linha, texto) {
    const celula = document.createElement("td");
    celula.textContent = texto;
    linha.appendChild(celula);
    return celula;
}

async function carregarConsentimentos() {
    mensagemConsentimentos.textContent = "";

    try {
        const resposta = await fetch("/consents/mine", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (resposta.status === 401) {
            window.location.replace("/login");
            return;
        }

        if (!resposta.ok) {
            throw new Error("Falha na consulta.");
        }

        const consentimentos = await resposta.json();

        tabelaConsentimentos.replaceChildren();

        if (consentimentos.length === 0) {
            const linha = document.createElement("tr");
            criarCelula(
                linha,
                "Nenhum consentimento encontrado."
            ).colSpan = 5;
            tabelaConsentimentos.appendChild(linha);
            return;
        }

        for (const consentimento of consentimentos) {
            const linha = document.createElement("tr");

            criarCelula(linha, `#${consentimento.consent_id}`);

            criarCelula(
                linha,
                descreverTipo(consentimento)
            );

            criarCelula(
                linha,
                new Date(
                    consentimento.expires_at_iso
                ).toLocaleString("pt-BR")
            );

            criarCelula(
                linha,
                descreverSituacao(consentimento)
            );

            const celulaAcao = document.createElement("td");

            if (consentimento.active && consentimento.valid) {
                const botao = document.createElement("button");
                botao.type = "button";
                botao.className = "botao-revogar";
                botao.textContent = "Revogar";

                botao.addEventListener("click", () => {
                    revogarConsentimento(
                        consentimento.consent_id
                    );
                });

                celulaAcao.appendChild(botao);
            } else {
                celulaAcao.textContent = "—";
            }

            linha.appendChild(celulaAcao);
            tabelaConsentimentos.appendChild(linha);
        }

    } catch (erro) {
        mensagemConsentimentos.textContent =
            "Não foi possível carregar os consentimentos.";
    }
}

async function revogarConsentimento(consentId) {
    const confirmado = window.confirm(
        `Deseja realmente revogar o consentimento #${consentId}?`
    );

    if (!confirmado) {
        return;
    }

    mensagemConsentimentos.textContent =
        "Processando revogação...";

    // Impedir novas ações enquanto a solicitação é processada.
    const botoes = document.querySelectorAll(".botao-revogar");
    botoes.forEach(botao => botao.disabled = true);

    try {
        const csrfResposta = await fetch("/auth/csrf", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!csrfResposta.ok) {
            throw new Error("Falha ao obter token CSRF.");
        }

        const { csrf_token } = await csrfResposta.json();

        const resposta = await fetch(
            `/consents/${consentId}/revoke`,
            {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "X-CSRF-Token": csrf_token
                }
            }
        );

        if (!resposta.ok) {
            throw new Error("Falha na revogação.");
        }

        await carregarConsentimentos();

        mensagemConsentimentos.textContent =
            "Consentimento revogado com sucesso.";

    } catch (erro) {
        mensagemConsentimentos.textContent =
            "Não foi possível revogar o consentimento.";

    } finally {
        document
            .querySelectorAll(".botao-revogar")
            .forEach(botao => botao.disabled = false);
    }
}

const formularioConcessao = document.getElementById(
    "form-conceder-consentimento"
);

const destinatarioSelect = document.getElementById(
    "destinatario"
);

const tipoSelect = document.getElementById(
    "tipo-consentimento"
);

const campoCategoria = document.getElementById(
    "campo-categoria"
);

const categoriaSelect = document.getElementById(
    "categoria-consentimento"
);

const validadeInput = document.getElementById(
    "validade-consentimento"
);

const mensagemConcessao = document.getElementById(
    "mensagem-concessao"
);

const botaoConceder = document.getElementById(
    "botao-conceder"
);


// Carregar profissionais e instituições disponíveis.
async function carregarDestinatarios() {
    destinatarioSelect.disabled = true;
    botaoConceder.disabled = true;

    try {
        const resposta = await fetch("/consents/recipients", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!resposta.ok) {
            throw new Error("Falha ao consultar destinatários.");
        }

        const destinatarios = await resposta.json();

        destinatarioSelect.replaceChildren();

        const inicial = document.createElement("option");
        inicial.value = "";
        inicial.textContent = "Selecione um destinatário";
        destinatarioSelect.appendChild(inicial);

        for (const destinatario of destinatarios) {
            const opcao = document.createElement("option");

            opcao.value = String(destinatario.id);

            const perfil = destinatario.entity_type === "institution"
                ? "Instituição"
                : "Profissional";

            opcao.textContent =
                `${destinatario.username} (${perfil})`;

            destinatarioSelect.appendChild(opcao);
        }

        if (destinatarios.length === 0) {
            mensagemConcessao.textContent =
                "Nenhum destinatário disponível.";
            return;
        }

        destinatarioSelect.disabled = false;
        botaoConceder.disabled = false;

    } catch (erro) {
        mensagemConcessao.textContent =
            "Não foi possível carregar os destinatários.";
    }
}


// Mostrar categoria apenas quando necessário.

tipoSelect.addEventListener("change", () => {
    const porCategoria = tipoSelect.value === "CATEGORIA";

    const porArquivos = (
        tipoSelect.value === "ARQUIVOS_ESPECIFICOS"
    );

    campoCategoria.hidden = !porCategoria;
    categoriaSelect.required = porCategoria;

    campoArquivos.hidden = !porArquivos;

    if (!porCategoria) {
        categoriaSelect.value = "";
    }

    if (!porArquivos) {
        const checkboxes = document.querySelectorAll(
            'input[name="arquivos-consentimento"]'
        );

        checkboxes.forEach(checkbox => {
            checkbox.checked = false;
        });
    }
});


// Definir um valor inicial de 24 horas.
const validadeInicial = new Date(
    Date.now() + 24 * 60 * 60 * 1000
);

const localDate = new Date(
    validadeInicial.getTime()
    - validadeInicial.getTimezoneOffset() * 60000
);

validadeInput.value = localDate
    .toISOString()
    .slice(0, 16);


// Conceder consentimento.
formularioConcessao.addEventListener(
    "submit",
    async (evento) => {
        evento.preventDefault();

        const recipientId = Number(destinatarioSelect.value);
        const consentType = tipoSelect.value;
        const expiration = Math.floor(
            new Date(validadeInput.value).getTime() / 1000
        );

        if (
            !Number.isInteger(recipientId) ||
            recipientId <= 0 ||
            !Number.isFinite(expiration) ||
            expiration <= Math.floor(Date.now() / 1000)
        ) {
            mensagemConcessao.textContent =
                "Verifique o destinatário e a validade.";
            return;
        }

        const dados = {
            recipient_id: recipientId,
            consent_type: consentType,
            expiration: expiration
        };

        if (consentType === "CATEGORIA") {
            if (!categoriaSelect.value) {
                mensagemConcessao.textContent =
                    "Selecione uma categoria.";
                return;
            }

            dados.category = categoriaSelect.value;
        }

        if (consentType === "ARQUIVOS_ESPECIFICOS") {
            const arquivosSelecionados = Array.from(
                document.querySelectorAll(
                    'input[name="arquivos-consentimento"]:checked'
                )
            ).map(checkbox => checkbox.value);

            if (arquivosSelecionados.length === 0) {
                mensagemConcessao.textContent =
                    "Selecione pelo menos um documento.";
                return;
            }

            dados.file_ids = arquivosSelecionados;
        }


        botaoConceder.disabled = true;
        mensagemConcessao.textContent =
            "Registrando consentimento...";

        try {
            const respostaCsrf = await fetch("/auth/csrf", {
                credentials: "same-origin",
                cache: "no-store"
            });

            if (!respostaCsrf.ok) {
                throw new Error("Falha ao obter CSRF.");
            }

            const { csrf_token } = await respostaCsrf.json();

            const resposta = await fetch("/consents/", {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": csrf_token
                },
                body: JSON.stringify(dados)
            });

            if (!resposta.ok) {
                throw new Error(
                    `Falha na concessão: HTTP ${resposta.status}`
                );
            }

            mensagemConcessao.textContent =
                "Consentimento concedido com sucesso.";

            // Atualizar a tabela com o novo consentimento.
            await carregarConsentimentos();

        } catch (erro) {
            mensagemConcessao.textContent =
                "Não foi possível conceder o consentimento.";
        } finally {
            botaoConceder.disabled = false;
        }
    }
);

const tabelaDocumentos = document.getElementById(
    "lista-documentos"
);

const mensagemDocumentos = document.getElementById(
    "mensagem-documentos"
);

function descreverCategoria(categoria) {
    const categorias = {
        RESULTADOS_LABORATORIAIS: "Resultados laboratoriais",
        EXAMES_IMAGEM: "Exames de imagem",
        HISTORICO_MEDICO: "Histórico médico"
    };

    return categorias[categoria] || "Categoria desconhecida";
}

async function carregarDocumentos() {
    mensagemDocumentos.textContent = "";

    try {
        const resposta = await fetch("/files/mine", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (resposta.status === 401) {
            window.location.replace("/login");
            return;
        }

        if (!resposta.ok) {
            throw new Error("Falha ao consultar documentos.");
        }

        const documentos = await resposta.json();

        tabelaDocumentos.replaceChildren();

        if (documentos.length === 0) {
            const linha = document.createElement("tr");
            const celula = document.createElement("td");

            celula.colSpan = 3;
            celula.textContent =
                "Nenhum documento registrado.";

            linha.appendChild(celula);
            tabelaDocumentos.appendChild(linha);
            return;
        }

        for (const documento of documentos) {
            const linha = document.createElement("tr");

            criarCelula(
                linha,
                descreverCategoria(documento.category)
            );

            criarCelula(
                linha,
                new Date(
                    documento.registered_at_iso
                ).toLocaleString("pt-BR")
            );

            criarCelula(
                linha,
                documento.registered_by
            );

            tabelaDocumentos.appendChild(linha);
        }

    } catch (erro) {
        mensagemDocumentos.textContent =
            "Não foi possível carregar os documentos.";
    }
}

async function carregarArquivosParaConsentimento() {
    mensagemArquivosConsentimento.textContent = "";
    listaArquivosConsentimento.replaceChildren();

    try {
        const resposta = await fetch("/files/mine", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!resposta.ok) {
            throw new Error("Falha ao consultar documentos.");
        }

        const documentos = await resposta.json();

        if (documentos.length === 0) {
            listaArquivosConsentimento.textContent =
                "Nenhum documento disponível para seleção.";
            return;
        }

        for (const documento of documentos) {
            const rotulo = document.createElement("label");
            rotulo.className = "arquivo-selecionavel";

            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.name = "arquivos-consentimento";
            checkbox.value = documento.file_id;

            const descricao = document.createElement("span");

            const categoria = descreverCategoria(
                documento.category
            );

            const data = new Date(
                documento.registered_at_iso
            ).toLocaleDateString("pt-BR");

            descricao.textContent =
                `${categoria} — ${data} — ${documento.registered_by}`;

            rotulo.appendChild(checkbox);
            rotulo.appendChild(descricao);

            listaArquivosConsentimento.appendChild(rotulo);
        }

    } catch (erro) {
        mensagemArquivosConsentimento.textContent =
            "Não foi possível carregar os documentos.";
    }
}

//Inicialização
carregarPaciente();