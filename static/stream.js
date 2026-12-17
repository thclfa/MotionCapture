const socket = io();

socket.on('connect', () => {
    console.log('Connected');
});

socket.on('disconnect', (err) => {
    console.log('Disconnected:', err);
});

socket.on('connect_error', (err) => {
    console.log('Connection error:', err.message);
});

// Camera frames (base64 from server)
socket.on('frame', (data) => {
    const videoImg = document.getElementById('video-stream');
    if (videoImg && data.image) {
        videoImg.src = 'data:image/jpeg;base64,' + data.image;
    }
});

socket.on('chat_message', (data) => {
    addMessage(data);
});

function addMessage(data) {
    const timestamp = new Date(data.timestamp * 1000);
    const hours = timestamp.getHours();
    let minutes = timestamp.getMinutes();
    minutes = minutes < 10 ? '0' + minutes : minutes;

    const $chatMessages = document.getElementById('chat-messages');
    const row = document.createElement('tr');
    row.innerHTML = `
        <td class="timestamp">${hours}:${minutes}</td>
        <td class="username">${data.username || 'anon'}</td>
        <td class="message">${data.message}</td>
    `;
    $chatMessages.appendChild(row);
    $chatMessages.scrollTop = $chatMessages.scrollHeight;
}

function sendMessage() {
    const input = document.getElementById('message-input');
    const text = input.value.trim();
    if (text) {
        socket.emit('chat_message', { message: text });
        input.value = '';
    }
}

function handleKeyPress(event) {
    if (event.keyCode === 13) {
        sendMessage();
    }
}