const textBox = document.getElementById("textbox");

const typeSpeed = 15; // milliseconds per character

// Global variable to track if dialogue is complete
let isDialogueComplete = false;

localStorage.setItem("checkedBulletin", false);

let dialogue = [];

let textProps = {
    dialogueIndex: -1,
    textIndex: 0
}

let dialogueHandler = {
    set: function (target, property, value, receiver) {
        return target[property] = value;
    }
};

const proxyText = new Proxy(textProps, dialogueHandler);
let proxy;


function revealText(text, proxy) {
    if (proxy.dialogueIndex == dialogue.length) {
        closeTextbox();
    } else if (proxy.textIndex < text.length) {
        textBox.textContent += text.charAt(proxy.textIndex);
        proxy.textIndex++;
        setTimeout(revealText, typeSpeed, text, proxy);
    } else if (proxy.textIndex == text.length) {
        enableClick();
        textBox.style.pointerEvents = "auto";
        textBox.style.cursor = "pointer";
    }
}

function disableClick() {
    textBox.removeEventListener("click", handleTextbox);
}

function enableClick() {
    textBox.addEventListener("click", handleTextbox);
}

function handleTextbox() {
    disableClick();
    textBox.style.pointerEvents = "none";
    textBox.textContent = '';
    proxy.dialogueIndex += 1;
    proxy.textIndex = 0;
    textBox.style.cursor = "wait";
    revealText(dialogue[proxy.dialogueIndex], proxy);
}

function closeTextbox() {
    textBox.classList.add("close-text");
    textBox.classList.remove("show-text");
    textBox.style.display = "none";
    // // Mark dialogue as complete and enable the door link
    isDialogueComplete = true;
    enableDoor();
}

function openTextbox() {
    textBox.classList.remove("close-text");
    textBox.classList.add("show-text");
    textBox.style.display = "block";
}

function enableDoor() {
    const doorArea = document.querySelector(".door-link");
    if (doorArea) {
        doorArea.style.opacity = "1";
        doorArea.style.pointerEvents = "auto";
        doorArea.style.cursor = "pointer";
    }
}

function addDialogue(arrayOfSentencesToAdd) {
    for (let sentence of arrayOfSentencesToAdd) {
        dialogue.push(sentence);
    }

    if (textBox.classList.contains('close-text') && proxy.dialogueIndex > -1) {
        proxy.dialogueIndex--;
        proxy.textIndex = 0;
        openTextbox();
        handleTextbox();
    } else if (proxy.dialogueIndex > -1
        && proxy.dialogueIndex == dialogue.length
        && proxy.textIndex == dialogue[dialogue.length - 1].length) {
        proxy.textIndex = 0;
        proxy.dialogue--;
    } else if (textBox.classList.contains('close-text')) {
        openTextbox();
        handleTextbox(); 
    } else if (!textBox.classList.contains('close-text') && proxy.dialogueIndex == -1) {
        proxy.dialogueIndex++;
        proxy.textIndex = 0;
        openTextbox();
        handleTextbox();
    }
}

function getSceneFromPath() {
    const path = window.location.pathname.replace(/^\/+|\/+$/g, "");
    return path || "home";
}

function initAiChallengeWidget() {
    if (window.location.pathname === "/") {
        return;
    }

    const wrapper = document.createElement("section");
    wrapper.id = "ai-challenge";
    wrapper.innerHTML = `
        <h3>AI Challenge</h3>
        <p id="ai-question-text">Need a custom puzzle for this room?</p>
        <input id="ai-answer-input" type="text" placeholder="Type your answer">
        <div class="ai-actions">
            <button id="ai-get-question" class="pointer" type="button">Get Question</button>
            <button id="ai-submit-answer" class="pointer" type="button">Check Answer</button>
        </div>
        <p id="ai-feedback"></p>
    `;
    document.body.appendChild(wrapper);

    const questionEl = document.getElementById("ai-question-text");
    const answerEl = document.getElementById("ai-answer-input");
    const feedbackEl = document.getElementById("ai-feedback");
    const getQuestionBtn = document.getElementById("ai-get-question");
    const submitAnswerBtn = document.getElementById("ai-submit-answer");

    const fetchSessionId = () => {
        let sessionId = localStorage.getItem("smartscapesSessionId");
        if (!sessionId) {
            sessionId = crypto.randomUUID();
            localStorage.setItem("smartscapesSessionId", sessionId);
        }
        return sessionId;
    };

    const fetchQuestion = async () => {
        feedbackEl.textContent = "Generating puzzle...";
        try {
            const response = await fetch("/api/question", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    session_id: fetchSessionId(),
                    scene: getSceneFromPath(),
                    context: "This is an escape room puzzle scene."
                })
            });

            if (!response.ok) {
                throw new Error("Question request failed.");
            }

            const data = await response.json();
            localStorage.setItem("smartscapesSessionId", data.session_id);
            questionEl.textContent = data.question;
            feedbackEl.textContent = data.hint ? `Hint: ${data.hint}` : "Question ready.";
            answerEl.focus();
        } catch (error) {
            feedbackEl.textContent = "Could not load a puzzle right now.";
        }
    };

    const checkAnswer = async () => {
        const answer = answerEl.value.trim();
        if (!answer) {
            feedbackEl.textContent = "Enter an answer first.";
            return;
        }

        feedbackEl.textContent = "Checking answer...";
        try {
            const response = await fetch("/api/question/check", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    session_id: fetchSessionId(),
                    scene: getSceneFromPath(),
                    answer: answer
                })
            });
            const data = await response.json();
            feedbackEl.textContent = data.message || "Checked.";

            if (data.ok) {
                answerEl.value = "";
                addDialogue(["The AI system accepted your answer. Confidence restored."]);
            } else if (data.hint) {
                addDialogue([`Hint: ${data.hint}`]);
            }
        } catch (error) {
            feedbackEl.textContent = "Could not verify answer right now.";
        }
    };

    getQuestionBtn.addEventListener("click", fetchQuestion);
    submitAnswerBtn.addEventListener("click", checkAnswer);
    answerEl.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
            checkAnswer();
        }
    });
}

window.addEventListener("load", initAiChallengeWidget);
