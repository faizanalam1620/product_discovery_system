# ui/streamlit_chat.py
"""Beautiful Streamlit Chat UI for Product Discovery System"""
import streamlit as st
import requests
from typing import List, Dict, Any
import time

ORCHESTRATOR_CONNECT_TIMEOUT_SECONDS = 300
ORCHESTRATOR_READ_TIMEOUT_SECONDS = 300  # 5 minutes

# Page config
st.set_page_config(
    page_title="Product Discovery System",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for beautiful styling
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    }
    .main-header {
        background: white;
        padding: 25px;
        border-radius: 15px;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        margin-bottom: 20px;
        text-align: center;
    }
    .chat-container {
        background: white;
        border-radius: 15px;
        padding: 20px;
        box-shadow: 0 8px 16px rgba(0,0,0,0.1);
        max-height: 600px;
        overflow-y: auto;
    }
    .user-message {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 15px 20px;
        border-radius: 20px 20px 5px 20px;
        margin: 12px 0;
        max-width: 80%;
        margin-left: auto;
        box-shadow: 0 4px 8px rgba(102, 126, 234, 0.3);
    }
    .assistant-message {
        background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
        color: #1a1a2e;
        padding: 15px 20px;
        border-radius: 20px 20px 20px 5px;
        margin: 12px 0;
        max-width: 80%;
        box-shadow: 0 4px 8px rgba(0,0,0,0.08);
        border: 1px solid #e0e0e0;
    }
    .assistant-message strong {
        color: #667eea;
    }
    .product-card {
        background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
        border: 2px solid #667eea;
        border-radius: 12px;
        padding: 18px;
        margin: 15px 0;
        box-shadow: 0 4px 12px rgba(102, 126, 234, 0.15);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    .product-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 16px rgba(102, 126, 234, 0.25);
    }
    .product-card h4 {
        color: #1a1a2e;
        font-size: 16px;
        font-weight: 600;
        margin: 0 0 8px 0;
    }
    .product-card p {
        color: #4a5568;
        margin: 5px 0;
    }
    .price-tag {
        background: linear-gradient(135deg, #4caf50 0%, #45a049 100%);
        color: white;
        padding: 6px 14px;
        border-radius: 20px;
        font-weight: bold;
        font-size: 14px;
        box-shadow: 0 2px 6px rgba(76, 175, 80, 0.3);
    }
    .category-tag {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 4px 12px;
        border-radius: 15px;
        font-size: 12px;
        font-weight: 500;
        display: inline-block;
        margin-bottom: 8px;
    }
    .rating-badge {
        background: #ffd700;
        color: #333;
        padding: 4px 10px;
        border-radius: 12px;
        font-size: 12px;
        font-weight: 600;
        display: inline-block;
        margin-left: 8px;
    }
    .typing-indicator {
        background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
        color: #1a1a2e;
        padding: 12px 16px;
        border-radius: 18px 18px 18px 4px;
        margin: 10px 0 14px 0;
        width: fit-content;
        border: 1px solid #d9dde7;
        font-weight: 500;
    }
</style>
""", unsafe_allow_html=True)


def initialize_session_state():
    """Initialize session state variables"""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "youtube_url" not in st.session_state:
        st.session_state.youtube_url = ""
    if "waiting_for_response" not in st.session_state:
        st.session_state.waiting_for_response = False


def render_header():
    """Render the main header"""
    st.markdown("""
    <div class="main-header">
        <h1 style="color: #667eea; margin: 0; font-size: 28px;">🔍 Product Discovery System</h1>
        <p style="color: #666; margin: 10px 0 0 0; font-size: 16px;">Chat with YouTube reviews & discover products with AI</p>
        <div style="margin-top: 15px; padding: 12px; background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%); border-radius: 8px;">
            <strong style="color: #667eea;">📦 Available Categories:</strong>
            <span style="margin-left: 12px; color: #4a5568; font-weight: 500;">Electronics (6)</span>
            <span style="margin-left: 15px; color: #4a5568; font-weight: 500;">Women's Clothing (6)</span>
            <span style="margin-left: 15px; color: #4a5568; font-weight: 500;">Men's Clothing (4)</span>
            <span style="margin-left: 15px; color: #4a5568; font-weight: 500;">Jewelery (4)</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_sidebar():
    """Render sidebar with YouTube URL input"""
    with st.sidebar:
        st.markdown("""
        <div style="background: white; padding: 25px; border-radius: 15px; box-shadow: 0 4px 15px rgba(0,0,0,0.1);">
            <h3 style="color: #667eea; margin-top: 0; font-size: 20px;">📹 YouTube Video</h3>
            <p style="font-size: 14px; color: #666; margin-top: 8px;">Enter a YouTube URL to analyze product reviews</p>
            <div style="margin-top: 12px; padding: 10px; background: #f5f7fa; border-radius: 8px; font-size: 12px; color: #666;">
                💡 Works with videos that have captions/transcripts available
            </div>
        </div>
        """, unsafe_allow_html=True)

        youtube_url = st.text_input(
            "YouTube URL",
            placeholder="https://www.youtube.com/watch?v=...",
            value=st.session_state.youtube_url,
            key="youtube_url_input"
        )

        if youtube_url != st.session_state.youtube_url:
            st.session_state.youtube_url = youtube_url

        st.divider()

        # API Status
        st.markdown("### 🔌 Service Status")
        youtube_status = check_service_status("http://localhost:18001/health")
        orchestrator_status = check_service_status("http://localhost:8000/health")

        status_html = """
        <div style="background: white; padding: 20px; border-radius: 15px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
            <div style="margin-bottom: 12px;">
                <strong style="color: #667eea;">📹 YouTube Agent</strong>
                <span style="float: right; color: {youtube_color}; font-weight: 600;">{youtube_status}</span>
            </div>
            <div>
                <strong style="color: #667eea;">🔄 Orchestrator</strong>
                <span style="float: right; color: {orchestrator_color}; font-weight: 600;">{orchestrator_status}</span>
            </div>
            <div style="margin-top: 15px; padding: 10px; background: #f5f7fa; border-radius: 8px; font-size: 12px; color: #666;">
                ℹ️ Product Agent runs on-demand via MCP
            </div>
        </div>
        """.format(
            youtube_color="#4caf50" if youtube_status else "#f44336",
            youtube_status="🟢 Online" if youtube_status else "🔴 Offline",
            orchestrator_color="#4caf50" if orchestrator_status else "#f44336",
            orchestrator_status="🟢 Online" if orchestrator_status else "🔴 Offline"
        )
        st.markdown(status_html, unsafe_allow_html=True)

        st.divider()

        # Example queries
        st.markdown("""
        <div style="background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 4px rgba(0,0,0,0.05);">
            <h3 style="color: #667eea; margin-top: 0;">💡 Example Queries</h3>
            <p style="font-size: 13px; color: #666; margin-bottom: 15px;">Try these queries for YouTube review analysis + similar product discovery:</p>
        </div>
        """, unsafe_allow_html=True)

        example_queries = [
            ("Summarize this video in 5 points", "📝 Summary"),
            ("What product is reviewed here? Give structured details", "📦 Product JSON"),
            ("What price is mentioned in this video?", "💰 Price"),
            ("Show me similar products like this", "🔁 Similar"),
            ("Show me alternatives under $100 from this video context", "🛍️ Alternatives"),
            ("Compare the key features mentioned in the video", "⚖️ Compare")
        ]

        for query, label in example_queries:
            col1, col2 = st.columns([3, 1])
            with col1:
                if st.button(query, key=f"example_{query}", use_container_width=True):
                    st.session_state.example_query = query
            with col2:
                st.markdown(f"<span style='background: #667eea; color: white; padding: 4px 10px; border-radius: 15px; font-size: 11px;'>{label}</span>", unsafe_allow_html=True)


def check_service_status(url: str) -> bool:
    """Check if a service is running"""
    try:
        response = requests.get(url, timeout=2)
        return response.status_code == 200
    except:
        return False


def render_chat_message(role: str, content: str, metadata: Dict[str, Any] = None):
    """Render a chat message"""
    if role == "user":
        st.markdown(f"""
        <div class="user-message">
            <strong style="font-size: 14px;">You:</strong>
            <span style="font-size: 15px; margin-left: 8px;">{content}</span>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="assistant-message">
            <strong style="font-size: 14px; color: #667eea;">🤖 Assistant:</strong>
            <div style="margin-top: 10px; font-size: 15px; line-height: 1.5;">{content}</div>
        </div>
        """, unsafe_allow_html=True)

        # Show product cards if available
        if metadata and metadata.get("products"):
            st.markdown("""
            <div style='margin-top: 20px; padding: 20px; background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%); border-radius: 12px; border: 2px dashed #667eea; box-shadow: 0 4px 8px rgba(102, 126, 234, 0.1);'>
                <h3 style='color: #667eea; margin: 0 0 15px 0; font-size: 18px;'>📦 Found Products</h3>
            </div>
            """, unsafe_allow_html=True)

            # Show up to 5 products
            for product in metadata["products"][:5]:
                render_product_card(product)


def render_product_card(product: Dict[str, Any]):
    """Render a product card"""
    price = product.get("price")
    price_display = f"${price:.2f}" if price else "Price not available"

    rating = product.get("rating")
    rating_display = f"{rating:.1f}★" if rating else "N/A"

    st.markdown(f"""
    <div class="product-card">
        <span class="category-tag">{product.get('category', 'Uncategorized')}</span>
        <h4 style="margin: 8px 0;">{product.get('name', 'Unknown Product')}</h4>
        <p style="color: #4a5568; margin: 8px 0; font-size: 14px;">{product.get('description', 'No description available')}</p>
        <div style="margin-top: 12px;">
            <span class="price-tag">{price_display}</span>
            <span class="rating-badge">⭐ {rating_display}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_typing_indicator():
    """Show typing indicator"""
    st.markdown("""
    <div class="typing-indicator">
        🤔 Thinking...
    </div>
    """, unsafe_allow_html=True)


def get_orchestrator_response(query: str, youtube_url: str = None) -> Dict[str, Any]:
    """Get response from orchestrator API"""
    try:
        payload = {"query": query}
        if youtube_url:
            payload["youtube_url"] = youtube_url

        print(f"DEBUG: Sending request to orchestrator: {payload}")

        response = requests.post(
            "http://localhost:8000/chat",
            json=payload,
            timeout=(ORCHESTRATOR_CONNECT_TIMEOUT_SECONDS, ORCHESTRATOR_READ_TIMEOUT_SECONDS),
        )
        response.raise_for_status()

        result = response.json()
        print(f"DEBUG: Received response: {result}")
        return result

    except requests.exceptions.RequestException as e:
        print(f"DEBUG: Request exception: {e}")
        return {
            "response": f"❌ Error communicating with the server: {str(e)}",
            "intent": None,
            "video_id": None,
            "products": None
        }
    except Exception as e:
        print(f"DEBUG: Unexpected exception: {e}")
        return {
            "response": f"❌ Unexpected error: {str(e)}",
            "intent": None,
            "video_id": None,
            "products": None
        }


def main():
    """Main function"""
    initialize_session_state()
    render_header()
    render_sidebar()

    # Main chat container
    st.markdown('<div class="chat-container">', unsafe_allow_html=True)

    # Display existing messages
    for message in st.session_state.messages:
        render_chat_message(message["role"], message["content"], message.get("metadata"))

    st.markdown('</div>', unsafe_allow_html=True)

    # Chat input
    user_input = st.chat_input("🔍 Try: summarize this video | what price is mentioned? | show similar products")

    # Check for example query
    if "example_query" in st.session_state:
        user_input = st.session_state.example_query
        del st.session_state["example_query"]

    if user_input:
        # Add user message to session state
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        # Render user message
        render_chat_message("user", user_input)

        typing_placeholder = st.empty()
        with typing_placeholder.container():
            render_typing_indicator()

        # Get response with status indicator
        with st.status("🤔 Thinking...", expanded=True) as status:
            response_data = get_orchestrator_response(
                user_input,
                st.session_state.youtube_url
            )
            status.update(label="✅ Response received!", state="complete")
        typing_placeholder.empty()

        # Add assistant response to session state
        st.session_state.messages.append({
            "role": "assistant",
            "content": response_data.get("response", ""),
            "metadata": {
                "intent": response_data.get("intent"),
                "video_id": response_data.get("video_id"),
                "products": response_data.get("products")
            }
        })

        # Render assistant response
        render_chat_message("assistant", response_data.get("response", ""), {
            "intent": response_data.get("intent"),
            "video_id": response_data.get("video_id"),
            "products": response_data.get("products")
        })


if __name__ == "__main__":
    main()
