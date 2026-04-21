const form = document.getElementById('chat-form');
const outputDiv = document.getElementById('output');

form.onsubmit = async (e) => {
    e.preventDefault();
    const formData = new FormData(form);
    
    // 表示のリセット
    let fullMarkdown = "";
    outputDiv.innerHTML = "<em>考え中...</em>";

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) throw new Error('通信エラーが発生しました');

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        outputDiv.innerHTML = ""; // 読み込み開始時にクリア

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            // 文字列をデコードして累積
            fullMarkdown += decoder.decode(value, { stream: true });

            // marked.js を使ってMarkdownをHTMLに変換して反映
            outputDiv.innerHTML = marked.parse(fullMarkdown);
            
            // 下までスクロール
            window.scrollTo(0, document.body.scrollHeight);
        }
    } catch (error) {
        outputDiv.innerHTML = `<span style="color: red;">エラー: ${error.message}</span>`;
    }
};