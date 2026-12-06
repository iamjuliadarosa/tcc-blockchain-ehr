
const formulario = document.getElementById("login-form");
const mensagem = document.getElementById("message");
const botao = formulario.querySelector("button");

formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();

    mensagem.textContent = "";
    botao.disabled = true;

    const username = document.getElementById("username").value;
    const password = document.getElementById("password").value;

    try {
        const resposta = await fetch("/auth/login", {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ username, password })
        });

        if (!resposta.ok) {
            if (resposta.status === 401) {
                mensagem.textContent = "Usuário ou senha inválidos.";
            } else {
                mensagem.textContent =
                    `Não foi possível realizar o login (HTTP ${resposta.status}).`;
            }
            return;
        }

        // Confirmar a identidade da sessão.
        const usuarioResposta = await fetch("/auth/me", {
            credentials: "same-origin"
        });

        if (!usuarioResposta.ok) {
            mensagem.textContent = "Não foi possível validar a sessão.";
            return;
        }
        const usuario = await usuarioResposta.json();
        const ehPaciente = (
            usuario.entity_type === "person" &&
            usuario.roles.includes("patient")
        );

        const ehProfissional = (
            usuario.entity_type === "person" &&
            usuario.roles.includes("professional")
        );

        const ehInstituicao = (
            usuario.entity_type === "institution"
        );

        if (ehPaciente) {
            window.location.replace("/painel-paciente");

        } else if (ehProfissional || ehInstituicao) {
            window.location.replace("/painel-profissional");

        } else {
            mensagem.textContent =
                "Usuário sem perfil habilitado para acessar a aplicação.";
        }
    } catch (erro) {
        console.error("Erro durante o login:", erro);

        mensagem.textContent =
            "Não foi possível concluir o login. Tente novamente.";
    } finally {
        botao.disabled = false;
        document.getElementById("password").value = "";
    }
});
