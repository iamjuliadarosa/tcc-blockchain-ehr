
const formularioDocumento = document.getElementById("form-documento");
const usernameElemento = document.getElementById("username");
const mensagemDocumento = document.getElementById("mensagem-documento");
const botaoRegistrar = document.getElementById("botao-registrar");
const botaoLogout = document.getElementById("logout");
const visualizadorTexto = document.getElementById(
    "conteudo-documento"
);

const visualizadorPdf = document.getElementById(
    "visualizador-pdf"
);

let urlPdfAtual = null;
const LIMITE_ARQUIVO = 10 * 1024 * 1024;


async function carregarProfissional() {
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

        // Identificar os papéis do usuário autenticado.
        const ehProfissional = (
            usuario.entity_type === "person" &&
            usuario.roles.includes("professional")
        );

        const ehInstituicao = (
            usuario.entity_type === "institution"
        );

        const ehPaciente = (
            usuario.entity_type === "person" &&
            usuario.roles.includes("patient")
        );

        // Verificar autorização para a área profissional.
        if (!ehProfissional && !ehInstituicao) {
            window.location.replace("/login");
            return;
        }

        // Identificar o usuário.
        usernameElemento.textContent = usuario.username;

        // Permitir navegação para a área do paciente
        // somente quando o usuário possuir esse papel.
        document.getElementById(
            "link-painel-paciente"
        ).hidden = !ehPaciente;

        // Exibir o painel após validar o perfil.
        document.getElementById(
            "painel-principal"
        ).hidden = false;

        // Carregar os consentimentos recebidos.
        //await carregarConsentimentosRecebidos();

    } catch (erro) {
        console.error("Erro ao carregar painel profissional:", erro);

        mensagemDocumento.textContent =
            "Não foi possível carregar os dados do profissional.";

        botaoRegistrar.disabled = true;
    }
}

formularioDocumento.addEventListener("submit", async (evento) => {
    evento.preventDefault();

    const usernamePaciente = document.getElementById(
        "username-paciente"
    ).value.trim();

    const categoria = document.getElementById(
        "categoria-documento"
    ).value;

    const arquivo = document.getElementById(
        "arquivo-documento"
    ).files[0];

    if (!usernamePaciente || !categoria || !arquivo) {
        mensagemDocumento.textContent =
            "Preencha todos os campos.";
        return;
    }

    if (arquivo.size > LIMITE_ARQUIVO) {
        mensagemDocumento.textContent =
            "O arquivo excede o limite de 10 MiB.";
        return;
    }

    botaoRegistrar.disabled = true;
    mensagemDocumento.textContent = "Registrando documento...";

    try {
        const respostaCsrf = await fetch("/auth/csrf", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!respostaCsrf.ok) {
            throw new Error("Falha ao obter token CSRF.");
        }

        const { csrf_token } = await respostaCsrf.json();

        const dados = new FormData();
        dados.append("username_paciente", usernamePaciente);
        dados.append("categoria", categoria);
        dados.append("arquivo", arquivo);

        const resposta = await fetch("/files/", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "X-CSRF-Token": csrf_token
            },
            body: dados
        });

        if (resposta.status === 401) {
            window.location.replace("/login");
            return;
        }

        if (!resposta.ok) {
            throw new Error(
                `Falha no registro: HTTP ${resposta.status}`
            );
        }

        mensagemDocumento.textContent =
            "Documento registrado com sucesso.";

        formularioDocumento.reset();

    } catch (erro) {
        mensagemDocumento.textContent =
            "Não foi possível registrar o documento. " +
            "Verifique os dados e tente novamente.";

    } finally {
        botaoRegistrar.disabled = false;
    }
});

botaoLogout.addEventListener(
    "click",
    async () => {
        botaoLogout.disabled = true;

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
            botaoLogout.disabled = false;
        }
    }
);

const tabelaConsentimentosRecebidos = document.getElementById(
    "lista-consentimentos-recebidos"
);

const mensagemConsentimentosRecebidos = document.getElementById(
    "mensagem-consentimentos-recebidos"
);

function descreverTipoConsentimento(consentimento) {
    const tipos = {
        HISTORICO_COMPLETO: "Histórico completo",
        CATEGORIA: "Por categoria",
        ARQUIVOS_ESPECIFICOS: "Arquivos específicos"
    };

    let descricao = tipos[consentimento.consent_type]
        || "Desconhecido";

    if (consentimento.category) {
        const categorias = {
            RESULTADOS_LABORATORIAIS: "Resultados laboratoriais",
            EXAMES_IMAGEM: "Exames de imagem",
            HISTORICO_MEDICO: "Histórico médico"
        };

        descricao += " — " + (
            categorias[consentimento.category]
            || consentimento.category
        );
    }

    if (consentimento.consent_type === "ARQUIVOS_ESPECIFICOS") {
        descricao += ` (${consentimento.file_count} arquivo(s))`;
    }

    return descricao;
}

function situacaoConsentimento(consentimento) {
    if (!consentimento.active) {
        return "Revogado";
    }

    if (!consentimento.valid) {
        return "Expirado";
    }

    return "Ativo";
}

function adicionarCelula(linha, texto) {
    const celula = document.createElement("td");
    celula.textContent = texto;
    linha.appendChild(celula);
}

async function carregarConsentimentosRecebidos() {
    mensagemConsentimentosRecebidos.textContent = "";

    try {
        const resposta = await fetch("/consents/received", {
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

        tabelaConsentimentosRecebidos.replaceChildren();

        if (consentimentos.length === 0) {
            const linha = document.createElement("tr");
            const celula = document.createElement("td");

            celula.colSpan = 5;
            celula.textContent =
                "Nenhum consentimento recebido.";

            linha.appendChild(celula);
            tabelaConsentimentosRecebidos.appendChild(linha);
            return;
        }

        for (const consentimento of consentimentos) {
            const linha = document.createElement("tr");

            adicionarCelula(
                linha,
                consentimento.patient_username
            );

            adicionarCelula(
                linha,
                descreverTipoConsentimento(consentimento)
            );

            adicionarCelula(
                linha,
                new Date(
                    consentimento.expires_at_iso
                ).toLocaleString("pt-BR")
            );

            
            adicionarCelula(
                linha,
                situacaoConsentimento(consentimento)
            );

            const celulaAcao = document.createElement("td");

            if (consentimento.valid) {
                const botao = document.createElement("button");

                botao.type = "button";
                botao.textContent = "Ver documentos";
                botao.className = "botao-ver-documentos";

                botao.addEventListener("click", () => {
                    carregarDocumentosAutorizados(
                        consentimento.consent_id,
                        consentimento.patient_username
                    );
                });

                celulaAcao.appendChild(botao);
            } else {
                celulaAcao.textContent = "—";
            }

            linha.appendChild(celulaAcao);

            tabelaConsentimentosRecebidos.appendChild(linha);

        }

    } catch (erro) {
        mensagemConsentimentosRecebidos.textContent =
            "Não foi possível carregar os consentimentos recebidos.";
    }
}

const secaoDocumentosAutorizados = document.getElementById(
    "secao-documentos-autorizados"
);

const descricaoConsentimentoSelecionado = document.getElementById(
    "descricao-consentimento-selecionado"
);

const tabelaDocumentosAutorizados = document.getElementById(
    "lista-documentos-autorizados"
);

const mensagemDocumentosAutorizados = document.getElementById(
    "mensagem-documentos-autorizados"
);

function descreverCategoriaDocumento(categoria) {
    const categorias = {
        RESULTADOS_LABORATORIAIS: "Resultados laboratoriais",
        EXAMES_IMAGEM: "Exames de imagem",
        HISTORICO_MEDICO: "Histórico médico"
    };

    return categorias[categoria] || categoria;
}

async function carregarDocumentosAutorizados(
    consentId,
    pacienteUsername
) {
    limparVisualizacao()
    secaoDocumentosAutorizados.hidden = false;

    descricaoConsentimentoSelecionado.textContent =
        `Consentimento #${consentId} — Paciente: ${pacienteUsername}`;

    tabelaDocumentosAutorizados.replaceChildren();

    mensagemDocumentosAutorizados.textContent =
        "Consultando documentos autorizados...";

    try {
        const resposta = await fetch(
            `/files/authorized/${consentId}`,
            {
                credentials: "same-origin",
                cache: "no-store"
            }
        );

        if (resposta.status === 401) {
            window.location.replace("/login");
            return;
        }

        if (resposta.status === 403) {
            mensagemDocumentosAutorizados.textContent =
                "Este consentimento não está mais válido.";
            await carregarConsentimentosRecebidos();
            return;
        }

        if (!resposta.ok) {
            throw new Error("Falha ao consultar documentos.");
        }

        const documentos = await resposta.json();

        if (documentos.length === 0) {
            mensagemDocumentosAutorizados.textContent =
                "Nenhum documento encontrado para este consentimento.";
            return;
        }

        for (const documento of documentos) {
            const linha = document.createElement("tr");

            adicionarCelula(
                linha,
                descreverCategoriaDocumento(documento.category)
            );

            adicionarCelula(
                linha,
                new Date(
                    documento.registered_at_iso
                ).toLocaleString("pt-BR")
            );

            
            adicionarCelula(
                linha,
                documento.registered_by
            );

            const celulaAcao = document.createElement("td");

            const botaoAcessar = document.createElement("button");
            botaoAcessar.type = "button";
            botaoAcessar.className = "botao-acessar-documento";
            botaoAcessar.textContent = "Acessar documento";

            botaoAcessar.addEventListener("click", () => {
                acessarDocumento(
                    documento.file_id,
                    consentId,
                    botaoAcessar
                );
            });

            celulaAcao.appendChild(botaoAcessar);
            linha.appendChild(celulaAcao);

            tabelaDocumentosAutorizados.appendChild(linha);
        }

        mensagemDocumentosAutorizados.textContent =
            `${documentos.length} documento(s) encontrado(s).`;

        secaoDocumentosAutorizados.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (erro) {
        mensagemDocumentosAutorizados.textContent =
            "Não foi possível consultar os documentos autorizados.";
    }
}

async function acessarDocumento(fileId, consentId, botao) {
    botao.disabled = true;

    mensagemDocumentosAutorizados.textContent =
        "Verificando autorização e recuperando documento...";

    try {
        // Obter token CSRF da sessão autenticada.
        const respostaCsrf = await fetch("/auth/csrf", {
            credentials: "same-origin",
            cache: "no-store"
        });

        if (!respostaCsrf.ok) {
            throw new Error("Falha ao obter token CSRF.");
        }

        const { csrf_token } = await respostaCsrf.json();

        // Solicitar o conteúdo ao serviço de arquivos.
        const resposta = await fetch(
            `/files/${encodeURIComponent(fileId)}/access`,
            {
                method: "POST",
                credentials: "same-origin",
                cache: "no-store",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": csrf_token
                },
                body: JSON.stringify({
                    consent_id: consentId
                })
            }
        );

        if (resposta.status === 401) {
            window.location.replace("/login");
            return;
        }

        if (resposta.status === 403) {
            mensagemDocumentosAutorizados.textContent =
                "Acesso negado. O consentimento pode " +
                "ter sido revogado, expirado ou não " +
                "abranger este documento.";

            return;
        }

        if (resposta.status === 409) {
            mensagemDocumentosAutorizados.textContent =
                "Falha de integridade. O documento " +
                "não pode ser recuperado.";

            return;
        }

        if (!resposta.ok) {
            throw new Error(
                `Falha na recuperação: HTTP ${resposta.status}`
            );
        }

        const resultado = await resposta.json();

        if (
            resultado.integrity_valid !== true ||
            typeof resultado.content_base64 !== "string"
        ) {
            throw new Error("Resposta de arquivo inválida.");
        }        
        
        // Limpar o documento anteriormente exibido.
        limparVisualizacao();

        // Converter o conteúdo Base64 recebido em bytes.
        const conteudoBinario = atob(resultado.content_base64);

        const bytes = Uint8Array.from(
            conteudoBinario,
            caractere => caractere.charCodeAt(0)
        );

        // Identificar o formato do documento pelo conteúdo.
        // A assinatura %PDF- indica um arquivo PDF.
        const ehPdf = (
            bytes.length >= 5 &&
            bytes[0] === 0x25 &&
            bytes[1] === 0x50 &&
            bytes[2] === 0x44 &&
            bytes[3] === 0x46 &&
            bytes[4] === 0x2D
        );

        if (ehPdf) {
            // Criar um documento PDF temporário na memória.
            const blobPdf = new Blob(
                [bytes],
                { type: "application/pdf" }
            );

            urlPdfAtual = URL.createObjectURL(blobPdf);

            visualizadorPdf.src = urlPdfAtual;
            visualizadorPdf.hidden = false;

        } else {
            // Arquivos de texto UTF-8.
            const textoDocumento = new TextDecoder(
                "utf-8",
                { fatal: true }
            ).decode(bytes);

            visualizadorTexto.textContent = textoDocumento;
            visualizadorTexto.hidden = false;
        }

        // Exibir informações ao profissional.
        document.getElementById(
            "informacoes-documento"
        ).textContent =
            `Categoria: ${descreverCategoriaDocumento(resultado.category)}`;

        document.getElementById(
            "mensagem-visualizacao"
        ).textContent =
            "Documento recuperado e integridade validada.";

        document.getElementById(
            "secao-visualizacao"
        ).hidden = false;

        document.getElementById(
            "secao-visualizacao"
        ).scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

        mensagemDocumentosAutorizados.textContent =
            "Documento acessado com sucesso.";



    } catch (erro) {
        mensagemDocumentosAutorizados.textContent =
            "Não foi possível recuperar o documento.";

    } finally {
        botao.disabled = false;
    }
}

document.getElementById("fechar-visualizacao")
    .addEventListener("click", limparVisualizacao);


function limparVisualizacao() {
    visualizadorTexto.textContent = "";
    visualizadorTexto.hidden = true;

    visualizadorPdf.removeAttribute("src");
    visualizadorPdf.hidden = true;

    if (urlPdfAtual) {
        URL.revokeObjectURL(urlPdfAtual);
        urlPdfAtual = null;
    }

    document.getElementById(
        "informacoes-documento"
    ).textContent = "";

    document.getElementById(
        "mensagem-visualizacao"
    ).textContent = "";

    document.getElementById(
        "secao-visualizacao"
    ).hidden = true;
}

carregarProfissional();
carregarConsentimentosRecebidos();