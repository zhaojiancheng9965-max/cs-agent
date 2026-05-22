/**
 * 优选生活馆 - 智能客服与导购 前端逻辑
 *
 * 功能：产品列表展示、聊天交互、流式输出、产品详情弹窗
 */

// ============ 全局状态 ============
const state = {
    conversationId: null,
    userId: null,
    products: [],
    currentCategory: '',
    isLoading: false,
    ws: null,
};

// ============ API基础URL ============
const API_BASE = window.location.origin;

// ============ DOM元素引用 ============
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const elements = {
    productList: $('#productList'),
    messages: $('#messages'),
    messageInput: $('#messageInput'),
    sendBtn: $('#sendBtn'),
    sidebarToggle: $('#sidebarToggle'),
    sidebarClose: $('#sidebarClose'),
    sidebar: $('#sidebar'),
    newChatBtn: $('#newChatBtn'),
    productDetailOverlay: $('#productDetailOverlay'),
    detailClose: $('#detailClose'),
    detailAskBtn: $('#detailAskBtn'),
};

// ============ 产品分类图标映射 ============
const categoryIcons = {
    '数码配件': '🎧',
    '美妆护肤': '💄',
    '生活家居': '🏠',
    '健康食品': '🥜',
};

// ============ 初始化 ============
document.addEventListener('DOMContentLoaded', async () => {
    await loadProducts();
    bindEvents();
    autoResizeInput();
});

// ============ 产品相关 ============

/**
 * 加载产品列表
 */
async function loadProducts(category = '') {
    try {
        const params = new URLSearchParams({ page_size: '50', status: 'on_sale' });
        if (category) params.set('category', category);

        const resp = await fetch(`${API_BASE}/api/products?${params}`);
        const data = await resp.json();

        state.products = data.products || [];
        renderProductList(state.products);
    } catch (err) {
        console.error('加载产品失败:', err);
        elements.productList.innerHTML = `
            <div class="empty-state">
                <div class="icon">😕</div>
                <p>加载产品失败，请刷新重试</p>
            </div>
        `;
    }
}

/**
 * 渲染产品列表
 */
function renderProductList(products) {
    if (!products.length) {
        elements.productList.innerHTML = `
            <div class="empty-state">
                <div class="icon">📦</div>
                <p>暂无相关产品</p>
            </div>
        `;
        return;
    }

    elements.productList.innerHTML = products.map(p => `
        <div class="product-card" data-id="${p.id}">
            <div class="product-card-top">
                <div class="product-icon">${categoryIcons[p.category] || '📦'}</div>
                <div class="product-card-info">
                    <div class="product-card-name">${escapeHtml(p.name)}</div>
                    <div class="product-card-category">${p.category}</div>
                </div>
            </div>
            <div class="product-card-bottom">
                <div>
                    <span class="product-price"><span class="symbol">¥</span>${p.price.toFixed(0)}</span>
                    ${p.original_price && p.original_price > p.price
                        ? `<span class="product-original-price">¥${p.original_price.toFixed(0)}</span>`
                        : ''}
                </div>
                <button class="product-card-action" data-id="${p.id}">咨询</button>
            </div>
        </div>
    `).join('');
}

/**
 * 显示产品详情弹窗
 */
function showProductDetail(productId) {
    const product = state.products.find(p => p.id === productId);
    if (!product) return;

    $('#detailImage').textContent = categoryIcons[product.category] || '📦';
    $('#detailName').textContent = product.name;
    $('#detailPrice').textContent = `¥${product.price.toFixed(0)}`;

    if (product.original_price && product.original_price > product.price) {
        const discount = Math.round((1 - product.price / product.original_price) * 100);
        $('#detailOriginal').textContent = `原价¥${product.original_price.toFixed(0)} (省${discount}%)`;
        $('#detailOriginal').style.display = '';
    } else {
        $('#detailOriginal').style.display = 'none';
    }

    $('#detailDesc').textContent = product.description || '';

    // 特性标签
    const featuresHtml = (product.features || []).map(f =>
        `<span class="feature-tag">${escapeHtml(f)}</span>`
    ).join('');
    $('#detailFeatures').innerHTML = featuresHtml;

    // 标签
    const tagsHtml = (product.tags || []).map(t =>
        `<span class="detail-tag">#${escapeHtml(t)}</span>`
    ).join('');
    $('#detailTags').innerHTML = tagsHtml;

    // 绑定咨询按钮
    elements.detailAskBtn.onclick = () => {
        sendMessage(`我想了解一下${product.name}`);
        closeProductDetail();
    };

    elements.productDetailOverlay.classList.add('active');
}

function closeProductDetail() {
    elements.productDetailOverlay.classList.remove('active');
}

// ============ 聊天相关 ============

/**
 * 发送消息（REST方式）
 */
async function sendMessage(text) {
    text = text || elements.messageInput.value.trim();
    if (!text || state.isLoading) return;

    // 添加用户消息气泡
    appendMessage('user', text);

    // 清空输入框
    elements.messageInput.value = '';
    elements.messageInput.style.height = 'auto';

    // 显示加载状态
    state.isLoading = true;
    elements.sendBtn.disabled = true;
    const loadingEl = appendLoading();

    try {
        const resp = await fetch(`${API_BASE}/api/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                user_id: state.userId,
                message: text,
                conversation_id: state.conversationId,
                channel: 'webchat',
            }),
        });

        const data = await resp.json();

        // 更新对话ID
        if (data.conversation_id) {
            state.conversationId = data.conversation_id;
        }

        // 移除加载状态
        loadingEl.remove();

        // 添加AI回复
        const replyEl = appendMessage('assistant', data.reply);

        // 渲染推荐产品卡片
        if (data.products && data.products.length > 0) {
            appendProductCards(replyEl, data.products);
        }

    } catch (err) {
        loadingEl.remove();
        appendMessage('assistant', '抱歉，网络似乎出了点问题，请稍后再试 😥');
        console.error('发送消息失败:', err);
    } finally {
        state.isLoading = false;
        elements.sendBtn.disabled = false;
        elements.messageInput.focus();
    }
}

/**
 * 添加消息气泡
 */
function appendMessage(role, content) {
    const div = document.createElement('div');
    div.className = `message ${role}`;

    const avatarText = role === 'user' ? '我' : '🤖';
    const formattedContent = formatContent(content);

    div.innerHTML = `
        <div class="avatar">${avatarText}</div>
        <div class="bubble">${formattedContent}</div>
    `;

    elements.messages.appendChild(div);
    scrollToBottom();

    return div;
}

/**
 * 添加加载指示
 */
function appendLoading() {
    const div = document.createElement('div');
    div.className = 'message assistant loading-message';
    div.innerHTML = `
        <div class="avatar">🤖</div>
        <div class="bubble">
            <div class="typing-indicator">
                <span></span><span></span><span></span>
            </div>
        </div>
    `;
    elements.messages.appendChild(div);
    scrollToBottom();
    return div;
}

/**
 * 添加产品卡片到消息中
 */
function appendProductCards(messageEl, products) {
    const container = document.createElement('div');
    container.className = 'message-products';

    products.forEach(p => {
        const card = document.createElement('div');
        card.className = 'msg-product-card';
        card.innerHTML = `
            <div class="msg-product-icon">${categoryIcons[p.category] || '📦'}</div>
            <div class="msg-product-info">
                <div class="msg-product-name">${escapeHtml(p.name)}</div>
                <div class="msg-product-desc">${escapeHtml(p.description || '').substring(0, 40)}...</div>
                <div class="msg-product-price">¥${p.price.toFixed(0)}</div>
            </div>
        `;
        card.addEventListener('click', () => showProductDetail(p.id));
        container.appendChild(card);
    });

    const bubble = messageEl.querySelector('.bubble');
    bubble.appendChild(container);
}

/**
 * 流式发送消息（WebSocket方式）
 */
async function sendMessageStream(text) {
    text = text || elements.messageInput.value.trim();
    if (!text || state.isLoading) return;

    // 添加用户消息
    appendMessage('user', text);
    elements.messageInput.value = '';
    elements.messageInput.style.height = 'auto';

    state.isLoading = true;
    elements.sendBtn.disabled = true;

    // 创建AI消息容器
    const assistantEl = document.createElement('div');
    assistantEl.className = 'message assistant';
    assistantEl.innerHTML = `
        <div class="avatar">🤖</div>
        <div class="bubble"></div>
    `;
    elements.messages.appendChild(assistantEl);

    const bubble = assistantEl.querySelector('.bubble');

    try {
        // 确保有conversation_id
        if (!state.conversationId) {
            // 先通过REST创建对话
            const initResp = await fetch(`${API_BASE}/api/chat`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    user_id: state.userId,
                    message: '__init__',
                    channel: 'webchat',
                }),
            });
            const initData = await initResp.json();
            state.conversationId = initData.conversation_id;
        }

        // 建立WebSocket连接
        const wsUrl = `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}/api/ws/chat/${state.conversationId}`;
        const ws = new WebSocket(wsUrl);
        state.ws = ws;

        let fullContent = '';
        let currentProducts = [];

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);

            if (data.type === 'chunk') {
                fullContent += data.content;
                bubble.innerHTML = formatContent(fullContent);
                scrollToBottom();
            } else if (data.type === 'products') {
                currentProducts = data.products;
                appendProductCards(assistantEl, data.products);
                scrollToBottom();
            } else if (data.type === 'done') {
                ws.close();
            } else if (data.type === 'intent') {
                // 可以显示意图信息
                console.log('意图:', data.intent, '置信度:', data.confidence);
            } else if (data.type === 'error') {
                bubble.innerHTML = `<p style="color:#e74c3c;">出错了：${escapeHtml(data.message)}</p>`;
                ws.close();
            }
        };

        ws.onerror = (err) => {
            console.error('WebSocket错误:', err);
            bubble.innerHTML = '连接中断，请重试 😥';
        };

        ws.onclose = () => {
            state.isLoading = false;
            elements.sendBtn.disabled = false;
            state.ws = null;
        };

        // 等待连接建立后发送消息
        ws.onopen = () => {
            ws.send(JSON.stringify({
                message: text,
                user_id: state.userId,
            }));
        };

    } catch (err) {
        bubble.innerHTML = '抱歉，连接出现问题，请稍后再试 😥';
        state.isLoading = false;
        elements.sendBtn.disabled = false;
        console.error('流式发送失败:', err);
    }
}

// ============ 新建对话 ============

function startNewConversation() {
    state.conversationId = null;
    elements.messages.innerHTML = `
        <div class="message assistant">
            <div class="avatar">🤖</div>
            <div class="bubble">
                <p>你好呀！👋 新的对话开始了，有什么我可以帮你的吗？</p>
                <div class="quick-replies">
                    <button class="quick-btn" data-msg="推荐一款降噪耳机">🎧 推荐降噪耳机</button>
                    <button class="quick-btn" data-msg="有什么保湿精华推荐？">💧 保湿精华推荐</button>
                    <button class="quick-btn" data-msg="送朋友什么礼物好？">🎁 送礼推荐</button>
                    <button class="quick-btn" data-msg="有什么优惠活动？">🔥 优惠活动</button>
                </div>
            </div>
        </div>
    `;
    bindQuickReplies();
}

// ============ 工具函数 ============

/**
 * 格式化消息内容（支持简单Markdown）
 */
function formatContent(text) {
    if (!text) return '';
    let html = escapeHtml(text);

    // 加粗
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');

    // 换行
    html = html.replace(/\n/g, '<br>');

    // 列表项
    html = html.replace(/^- (.*?)(<br>|$)/gm, '<li>$1</li>');
    html = html.replace(/(<li>.*?<\/li>)+/g, '<ul>$&</ul>');

    // 数字列表
    html = html.replace(/^\d+\. (.*?)(<br>|$)/gm, '<li>$1</li>');

    return html;
}

/**
 * HTML转义
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

/**
 * 滚动到底部
 */
function scrollToBottom() {
    requestAnimationFrame(() => {
        elements.messages.scrollTop = elements.messages.scrollHeight;
    });
}

/**
 * 输入框自动调整高度
 */
function autoResizeInput() {
    const input = elements.messageInput;
    input.addEventListener('input', () => {
        input.style.height = 'auto';
        input.style.height = Math.min(input.scrollHeight, 120) + 'px';
    });
}

// ============ 事件绑定 ============

function bindEvents() {
    // 发送按钮
    elements.sendBtn.addEventListener('click', () => sendMessage());

    // 回车发送（Shift+Enter换行）
    elements.messageInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // 分类筛选
    $$('.cat-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            $$('.cat-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            const category = btn.dataset.category;
            state.currentCategory = category;
            loadProducts(category);
        });
    });

    // 产品卡片点击（事件委托）
    elements.productList.addEventListener('click', (e) => {
        const card = e.target.closest('.product-card');
        const actionBtn = e.target.closest('.product-card-action');

        if (actionBtn) {
            const productId = parseInt(actionBtn.dataset.id);
            const product = state.products.find(p => p.id === productId);
            if (product) {
                sendMessage(`我想了解一下${product.name}`);
            }
        } else if (card) {
            const productId = parseInt(card.dataset.id);
            showProductDetail(productId);
        }
    });

    // 侧栏切换（移动端）
    elements.sidebarToggle.addEventListener('click', () => {
        elements.sidebar.classList.add('open');
        getOrCreateOverlay().classList.add('active');
    });

    elements.sidebarClose.addEventListener('click', () => {
        elements.sidebar.classList.remove('open');
        getOrCreateOverlay().classList.remove('active');
    });

    // 新建对话
    elements.newChatBtn.addEventListener('click', startNewConversation);

    // 关闭产品详情
    elements.detailClose.addEventListener('click', closeProductDetail);
    elements.productDetailOverlay.addEventListener('click', (e) => {
        if (e.target === elements.productDetailOverlay) closeProductDetail();
    });

    // 快捷回复按钮
    bindQuickReplies();
}

/**
 * 绑定快捷回复按钮
 */
function bindQuickReplies() {
    $$('.quick-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const msg = btn.dataset.msg;
            if (msg) sendMessage(msg);
        });
    });
}

/**
 * 获取或创建侧栏遮罩
 */
function getOrCreateOverlay() {
    let overlay = document.querySelector('.sidebar-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.className = 'sidebar-overlay';
        overlay.addEventListener('click', () => {
            elements.sidebar.classList.remove('open');
            overlay.classList.remove('active');
        });
        document.body.appendChild(overlay);
    }
    return overlay;
}
