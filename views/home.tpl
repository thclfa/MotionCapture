<!DOCTYPE html>
<html lang="en/au">
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
    <title>It hurts when IP</title>
    <style>

    :root {
        --timestamp-color-dark: rgb(103, 140, 140);
        --message-color-dark: rgb(255, 255, 255);
        --username-color-dark: rgb(255, 255, 255);
        --background-color-dark: rgb(49, 51, 56);
        --background-color2-dark: rgb(43, 45, 49);
        --input-color-dark: rgb(56, 58, 64);

        --timestamp-color-light: rgb(128, 128, 128);
        --message-color-light: rgb(0, 0, 0);
        --username-color-light: rgb(0, 0, 0);
        --background-color-light: rgb(255, 255, 255);
        --background-color2-light: rgb(245, 245, 245);
        --input-color-light: rgb(255, 255, 255);

        --chat-font-size: 11pt;
    }

    .dark-mode {
        --timestamp-color: var(--timestamp-color-dark);
        --message-color: var(--message-color-dark);
        --username-color: var(--username-color-dark);
        --background-color: var(--background-color-dark);
        --background-color2: var(--background-color2-dark);
        --input-color: var(--input-color-dark);
    }

    .light-mode {
        --timestamp-color: var(--timestamp-color-light);
        --message-color: var(--message-color-light);
        --username-color: var(--username-color-light);
        --background-color: var(--background-color-light);
        --background-color2: var(--background-color2-light);
        --input-color: var(--input-color-light);
    }

    body {
        font-family: Arial, Helvetica, sans-serif;
        margin: 0;
        padding: 0;
        box-sizing: border-box;
    }
    body, html {
        height: 100%;
        margin: 0;
        padding: 0;
        overflow: hidden; /* Prevent scrolling */
        background-color: var(--background-color2);
    }

    #chat-container {
        width: 100%;
        height: 100%;
        display: flex;
        flex-direction: column;
        border: none; /* Optional: Remove border for full-screen app feel */
        background-color: var(--background-color);
    }

    #chat-window {
        flex-grow: 1;
        overflow-y: auto;
        background-color: #f4f4f4;
        padding: 10px;
    }

    #chat-messages {
        list-style: none;
        margin: 0;
        padding: 0;
    }

    #chat-window {
        background-color: var(--background-color);
    }

    td.timestamp {
        color: var(--message-color);
        opacity: 0.6;
        font-size: calc(var(--chat-font-size) * 0.7);
        vertical-align: bottom;
    }

    td.message {
        color: var(--message-color);
        font-size: var(--chat-font-size);
    }

    td.username {
        color: var(--username-color);
        padding-left: 20px;
        padding-right: 20px;
        font-weight: bold;
        font-size: var(--chat-font-size);
    }

    #input-container {
        display: flex;
        padding: 10px;
    }

    #message-input {
        border: 0;
        flex-grow: 1;
        padding: 10px;
        border-radius: 20px;
        color: var(--message-color);
        background-color: var(--input-color);
    }

    #message-input:focus {
        outline: none;
    }

    #message-input::placeholder {
        color: var(--message-color);
        opacity: 0.4;
    }

    /* Responsive Design */
    @media (min-width: 600px) {
        #chat-container {
            width: 80vw;
            height: 80vh;
            margin: 5vh auto;
            border-radius: 20px;
        }
    }
</style>

</head>
<body class="dark-mode">

<div id="chat-container">
    <div id="chat-window">
        <img id="video-stream" style="width: 100%; height: 100%; object-fit: contain;">
    </div>
    <div id="input-container">
        <input type="text" id="message-input" placeholder="Message #{{ csrf_token }}" onkeypress="handleKeyPress(event)">
        <input id="csrf_token" value="{{ csrf_token }}" hidden/>
    </div>
</div>

</body>
<script src="https://code.jquery.com/jquery-3.7.1.slim.min.js" integrity="sha256-kmHvs0B+OpCW5GVHUNjv9rOmY0IvSIRcf7zGUDTDQM8=" crossorigin="anonymous"></script>
<script>
    const wsProtocol = (window.location.protocol === 'https:') ? 'wss:' : 'ws:';
    const wsHost = window.location.host;
    const wsURL = `${wsProtocol}//${wsHost}/websocket`;
    console.log(wsURL);
    const ws = new WebSocket(wsURL);
    const $chatMessages = $('#chat-messages');

    // Add an event listener for when the connection opens
    ws.onopen = function() {
        console.log("WebSocket connection established");
    };

    // Add an event listener for when the connection closes
    ws.onclose = function() {
        console.log("WebSocket connection closed");
    };

    // Add an event listener for potential errors
    ws.onerror = function(error) {
        console.error("WebSocket error:", error);
    };

    ws.onmessage = function(event) {
        if (typeof event.data === 'string') {
            // Text data
            const data = JSON.parse(event.data);
            addMessage(data);
            saveMessage(data);

        } else if (event.data instanceof Blob) {
            // Binary data (camera frame)
            const url = URL.createObjectURL(event.data);
            const videoImg = document.getElementById('video-stream');
            if (videoImg) {
                // Revoke old URL to prevent memory leak
                if (videoImg.src.startsWith('blob:')) {
                    URL.revokeObjectURL(videoImg.src);
                }
                videoImg.src = url;
            }
        }
    };

    function addMessage(data) {
        const timestamp = new Date(data.timestamp * 1000);
        var hours = timestamp.getHours();
        var minutes = timestamp.getMinutes();

        // Pad single digit minutes with a leading zero
        minutes = minutes < 10 ? '0' + minutes : minutes;

        $chatMessages.append(`
            <tr>
                <td class="timestamp">${hours}:${minutes}</td>
                <td class="username">${data.username}</td>
                <td class="message">${data.message}</td>
            </tr>
        `);
    }

    function sendMessage() {
        const input = $('#message-input');
        console.log(input);
        // let data = JSON.stringify({'message': input.val()});  // Use .val() for jQuery objects
        // console.log(data);
        // ws.send(data);
        ws.send(input.val());
        input.val('');  // Clear the input field using .val('')
    }


    function sendFile() {
        const maxFileSize = 1024 * 1024 * 1024  // 1gb max limit
        const fileInput = document.getElementById('file-input');
        const file = fileInput.files[0];
        if (file && file.size <= maxFileSize) {
            ws.send(file);
        }
    }

    function handleKeyPress(event) {
        if (event.keyCode === 13 /* enter key */) {
            sendMessage();
        }
    }

    window.onload = function () {
        // Load all stored messages :D
        loadMessages();
    }

    function saveMessage(data) {
        let messages = JSON.parse(localStorage.getItem('chatMessages')) || [];
        messages.push(data);
        localStorage.setItem('chatMessages', JSON.stringify(messages));
    }

    function loadMessages() {
        let messages = JSON.parse(localStorage.getItem('chatMessages')) || [];
        messages.forEach(data => {
            addMessage(data);
        });
    }
</script>
</html>
