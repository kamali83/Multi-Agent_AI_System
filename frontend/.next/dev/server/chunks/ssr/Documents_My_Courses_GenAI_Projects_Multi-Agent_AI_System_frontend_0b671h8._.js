module.exports = [
"[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx [app-ssr] (ecmascript)", ((__turbopack_context__) => {
"use strict";

__turbopack_context__.s([
    "default",
    ()=>ChatPage
]);
var __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/node_modules/next/dist/server/route-modules/app-page/vendored/ssr/react-jsx-dev-runtime.js [app-ssr] (ecmascript)");
var __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__ = __turbopack_context__.i("[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/node_modules/next/dist/server/route-modules/app-page/vendored/ssr/react.js [app-ssr] (ecmascript)");
"use client";
;
;
function ChatPage() {
    const [messages, setMessages] = (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useState"])([]);
    const [input, setInput] = (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useState"])("");
    const [isLoading, setIsLoading] = (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useState"])(false);
    const [sessionId, setSessionId] = (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useState"])("");
    const [mounted, setMounted] = (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useState"])(false);
    (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useEffect"])(()=>{
        setSessionId(crypto.randomUUID());
        setMounted(true);
    }, []);
    const messagesEndRef = (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useRef"])(null);
    const textareaRef = (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useRef"])(null);
    const scrollToBottom = ()=>messagesEndRef.current?.scrollIntoView({
            behavior: "smooth"
        });
    (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["useEffect"])(scrollToBottom, [
        messages
    ]);
    const sendMessage = async ()=>{
        if (!input.trim() || isLoading) return;
        const userMessage = input.trim();
        setInput("");
        setMessages((prev)=>[
                ...prev,
                {
                    role: "user",
                    content: userMessage,
                    timestamp: new Date()
                }
            ]);
        setIsLoading(true);
        try {
            const controller = new AbortController();
            const timeout = setTimeout(()=>controller.abort(), 120000); // 2 min timeout
            const res = await fetch("http://localhost:8001/langgraph/run", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    query: userMessage,
                    session_id: sessionId
                }),
                signal: controller.signal
            });
            clearTimeout(timeout);
            if (!res.ok) {
                const errText = await res.text();
                throw new Error(`HTTP ${res.status}: ${errText}`);
            }
            const data = await res.json();
            let content = data.final_output || "No response generated.";
            // Show reflection info if available
            if (data.reflection_rounds > 0) {
                content += `\n\n---\n*Reflection rounds: ${data.reflection_rounds}`;
                if (data.reflection_score?.overall) {
                    content += ` | Quality score: ${(data.reflection_score.overall * 100).toFixed(0)}%`;
                }
                if (data.critic_verdict) {
                    content += ` | Critic: ${data.critic_verdict}`;
                }
                content += "*";
            }
            if (data.error) {
                content = `Error: ${data.error}`;
            }
            setMessages((prev)=>[
                    ...prev,
                    {
                        role: "assistant",
                        content,
                        timestamp: new Date()
                    }
                ]);
        } catch (err) {
            const errorMsg = err.name === "AbortError" ? "Request timed out (2 min). The model may be loading — try again." : `Error: ${err.message}`;
            setMessages((prev)=>[
                    ...prev,
                    {
                        role: "assistant",
                        content: errorMsg,
                        timestamp: new Date()
                    }
                ]);
        } finally{
            setIsLoading(false);
        }
    };
    const handleKeyDown = (e)=>{
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    };
    return /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
        className: "flex flex-col h-screen max-w-4xl mx-auto",
        children: [
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("header", {
                className: "flex items-center justify-between p-4 border-b border-gray-800",
                children: [
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("h1", {
                                className: "text-xl font-bold text-blue-400",
                                children: "Multi-Agent AI"
                            }, void 0, false, {
                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                lineNumber: 95,
                                columnNumber: 11
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("p", {
                                className: "text-xs text-gray-500",
                                children: "LangGraph + Ollama (Llama 3) — Local"
                            }, void 0, false, {
                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                lineNumber: 96,
                                columnNumber: 11
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                        lineNumber: 94,
                        columnNumber: 9
                    }, this),
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        className: "flex items-center gap-3",
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                className: "text-xs text-gray-600",
                                suppressHydrationWarning: true,
                                children: mounted && sessionId ? `Session: ${sessionId.slice(0, 8)}` : ""
                            }, void 0, false, {
                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                lineNumber: 99,
                                columnNumber: 11
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                onClick: ()=>setMessages([]),
                                className: "px-3 py-1 rounded text-sm bg-gray-800 text-gray-400 hover:bg-gray-700",
                                children: "Clear"
                            }, void 0, false, {
                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                lineNumber: 102,
                                columnNumber: 11
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                        lineNumber: 98,
                        columnNumber: 9
                    }, this)
                ]
            }, void 0, true, {
                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                lineNumber: 93,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("main", {
                className: "flex-1 overflow-y-auto p-4 space-y-4",
                children: [
                    messages.length === 0 && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        className: "flex items-center justify-center h-full text-gray-500",
                        children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                            className: "text-center",
                            children: [
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("p", {
                                    className: "text-4xl mb-4",
                                    children: "🤖"
                                }, void 0, false, {
                                    fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                    lineNumber: 116,
                                    columnNumber: 15
                                }, this),
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("p", {
                                    className: "text-lg font-medium",
                                    children: "Multi-Agent AI System"
                                }, void 0, false, {
                                    fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                    lineNumber: 117,
                                    columnNumber: 15
                                }, this),
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("p", {
                                    className: "text-sm mt-2 max-w-md",
                                    children: "Powered by LangGraph + Ollama (Llama 3). Ask anything — the system routes through Planner, Research, Reasoning, Writer, Reflection, and Critic agents automatically."
                                }, void 0, false, {
                                    fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                    lineNumber: 118,
                                    columnNumber: 15
                                }, this),
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "mt-6 flex flex-wrap justify-center gap-2",
                                    children: [
                                        "What are microservices?",
                                        "Explain transformer architecture",
                                        "Compare SQL vs NoSQL databases",
                                        "What is RAG in AI?"
                                    ].map((q)=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                                            onClick: ()=>{
                                                setInput(q);
                                            },
                                            className: "px-3 py-1.5 text-xs bg-gray-800 text-gray-400 rounded-full hover:bg-gray-700 hover:text-gray-200",
                                            children: q
                                        }, q, false, {
                                            fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                            lineNumber: 130,
                                            columnNumber: 19
                                        }, this))
                                }, void 0, false, {
                                    fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                    lineNumber: 123,
                                    columnNumber: 15
                                }, this)
                            ]
                        }, void 0, true, {
                            fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                            lineNumber: 115,
                            columnNumber: 13
                        }, this)
                    }, void 0, false, {
                        fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                        lineNumber: 114,
                        columnNumber: 11
                    }, this),
                    messages.map((msg, i)=>/*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                            className: msg.role === "user" ? "message-user" : "message-assistant",
                            children: [
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "text-xs text-gray-500 mb-1",
                                    children: msg.role === "user" ? "You" : "AI"
                                }, void 0, false, {
                                    fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                    lineNumber: 144,
                                    columnNumber: 13
                                }, this),
                                /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                    className: "whitespace-pre-wrap text-sm leading-relaxed",
                                    children: msg.content
                                }, void 0, false, {
                                    fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                    lineNumber: 147,
                                    columnNumber: 13
                                }, this)
                            ]
                        }, i, true, {
                            fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                            lineNumber: 143,
                            columnNumber: 11
                        }, this)),
                    isLoading && /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        className: "message-assistant",
                        children: [
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "text-xs text-gray-500 mb-1",
                                children: "AI"
                            }, void 0, false, {
                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                lineNumber: 152,
                                columnNumber: 13
                            }, this),
                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                className: "flex items-center gap-2 text-gray-400 text-sm",
                                children: [
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                                        className: "typing-indicator",
                                        children: [
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                children: "●"
                                            }, void 0, false, {
                                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                                lineNumber: 154,
                                                columnNumber: 49
                                            }, this),
                                            " ",
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                children: "●"
                                            }, void 0, false, {
                                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                                lineNumber: 154,
                                                columnNumber: 64
                                            }, this),
                                            " ",
                                            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                                children: "●"
                                            }, void 0, false, {
                                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                                lineNumber: 154,
                                                columnNumber: 79
                                            }, this)
                                        ]
                                    }, void 0, true, {
                                        fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                        lineNumber: 154,
                                        columnNumber: 15
                                    }, this),
                                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("span", {
                                        children: "Thinking..."
                                    }, void 0, false, {
                                        fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                        lineNumber: 155,
                                        columnNumber: 15
                                    }, this)
                                ]
                            }, void 0, true, {
                                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                                lineNumber: 153,
                                columnNumber: 13
                            }, this)
                        ]
                    }, void 0, true, {
                        fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                        lineNumber: 151,
                        columnNumber: 11
                    }, this),
                    /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                        ref: messagesEndRef
                    }, void 0, false, {
                        fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                        lineNumber: 159,
                        columnNumber: 9
                    }, this)
                ]
            }, void 0, true, {
                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                lineNumber: 112,
                columnNumber: 7
            }, this),
            /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("footer", {
                className: "p-4 border-t border-gray-800",
                children: /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("div", {
                    className: "flex gap-2",
                    children: [
                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("textarea", {
                            ref: textareaRef,
                            value: input,
                            onChange: (e)=>setInput(e.target.value),
                            onKeyDown: handleKeyDown,
                            placeholder: "Type your message...",
                            rows: 1,
                            disabled: isLoading,
                            suppressHydrationWarning: true,
                            className: "flex-1 bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50"
                        }, void 0, false, {
                            fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                            lineNumber: 165,
                            columnNumber: 11
                        }, this),
                        /*#__PURE__*/ (0, __TURBOPACK__imported__module__$5b$project$5d2f$Documents$2f$My_Courses$2f$GenAI_Projects$2f$Multi$2d$Agent_AI_System$2f$frontend$2f$node_modules$2f$next$2f$dist$2f$server$2f$route$2d$modules$2f$app$2d$page$2f$vendored$2f$ssr$2f$react$2d$jsx$2d$dev$2d$runtime$2e$js__$5b$app$2d$ssr$5d$__$28$ecmascript$29$__["jsxDEV"])("button", {
                            onClick: sendMessage,
                            suppressHydrationWarning: true,
                            disabled: isLoading || !input.trim(),
                            className: "px-4 py-2 bg-blue-600 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed",
                            children: isLoading ? "..." : "Send"
                        }, void 0, false, {
                            fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                            lineNumber: 176,
                            columnNumber: 11
                        }, this)
                    ]
                }, void 0, true, {
                    fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                    lineNumber: 164,
                    columnNumber: 9
                }, this)
            }, void 0, false, {
                fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
                lineNumber: 163,
                columnNumber: 7
            }, this)
        ]
    }, void 0, true, {
        fileName: "[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/app/page.tsx",
        lineNumber: 91,
        columnNumber: 5
    }, this);
}
}),
"[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/node_modules/next/dist/server/route-modules/app-page/vendored/ssr/react-jsx-dev-runtime.js [app-ssr] (ecmascript)", ((__turbopack_context__, module, exports) => {
"use strict";

module.exports = __turbopack_context__.r("[project]/Documents/My_Courses/GenAI_Projects/Multi-Agent_AI_System/frontend/node_modules/next/dist/server/route-modules/app-page/module.compiled.js [app-ssr] (ecmascript)").vendored['react-ssr'].ReactJsxDevRuntime;
}),
];

//# sourceMappingURL=Documents_My_Courses_GenAI_Projects_Multi-Agent_AI_System_frontend_0b671h8._.js.map