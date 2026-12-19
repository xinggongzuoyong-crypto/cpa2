    @st.cache_data(ttl=60)
    def get_ai_memories():
        res = supabase.table("ai_memory").select("id, rule_text").order("id", desc=False).execute()
        return res.data if res.data else []

    if "ai_win_open" not in st.session_state:
        st.session_state.ai_win_open = False

    @st.fragment
    def render_floating_ai_widget():
        memories = get_ai_memories()
        st.markdown('<div class="ai-win-anchor"></div>', unsafe_allow_html=True)
        if not st.session_state.ai_win_open:
            if st.button("💬 展开 AI 客服", type="primary", key="open_ai_btn"):
                st.session_state.ai_win_open = True
                st.rerun()
        else:
            with st.container(border=True):
                h1, h2, h3 = st.columns([5.8, 2.2, 2.0])
                with h1: st.markdown("**🤖 智能助手** *(拖动标题移动)*")
                with h2:
                    if st.button("清空", key="clear_chat_btn", use_container_width=True):
                        st.session_state.messages = [{"role": "assistant", "content": f"对话已清空！已加载 {len(memories)} 条团队经验。"}]
                        st.rerun()
                with h3:
                    if st.button("➖ 缩小", key="min_ai_btn", use_container_width=True):
                        st.session_state.ai_win_open = False
                        st.rerun()

                with st.expander(f"🧠 团队经验库 ({len(memories)}条)", expanded=False):
                    new_rule = st.text_input("输入新经验让 AI 永久记住：", placeholder="例如：三单客损超4500预警停量", key="teach_ai_input")
                    if st.button("➕ 永久记住此经验", use_container_width=True):
                        if new_rule.strip():
                            supabase.table("ai_memory").insert({"rule_text": new_rule.strip()}).execute()
                            get_ai_memories.clear()
                            st.rerun()
                    if memories:
                        for m in memories:
                            mc1, mc2 = st.columns([8.5, 1.5])
                            mc1.caption(f"• {m['rule_text']}")
                            if mc2.button("×", key=f"del_mem_{m['id']}"):
                                supabase.table("ai_memory").delete().eq("id", m["id"]).execute()
                                get_ai_memories.clear()
                                st.rerun()

                if "messages" not in st.session_state:
                    st.session_state.messages = [{"role": "assistant", "content": f"你好！当前北京时间 **{bj_clock_str}**，已加载 **{len(memories)}** 条团队经验。按住窗口**左上角 `↖` 可自由缩放**！"}]

                chat_box = st.container(height=280)
                for msg in st.session_state.messages:
                    chat_box.chat_message(msg["role"]).write(msg["content"])

                if prompt := st.chat_input("提问分析，或输入【记住：...】教我", key="float_ai_input"):
                    st.session_state.messages.append({"role": "user", "content": prompt})
                    chat_box.chat_message("user").write(prompt)

                    if prompt.strip().startswith(("记住", "学习", "规则")):
                        clean_rule = prompt.strip().lstrip("记住学习规则：: ").strip()
                        if clean_rule:
                            supabase.table("ai_memory").insert({"rule_text": clean_rule}).execute()
                            get_ai_memories.clear()
                            reply = f"✅ **已永久学习并同步给全团队！**\n经验：**“{clean_rule}”**"
                            chat_box.chat_message("assistant").write(reply)
                            st.session_state.messages.append({"role": "assistant", "content": reply})
                            st.rerun()

                    with chat_box.chat_message("assistant"):
                        with st.spinner("正在全库检索全部明细数据并分析..."):
                            try:
                                b_url = ("https://openrouter." + "ai/api/v1") if "OpenRouter" in ai_provider else (("https://api." + "groq" + ".com/openai/v1") if "Groq" in ai_provider else ("https://api." + "deepseek" + ".com"))
                                m_name = "deepseek/deepseek-chat" if "OpenRouter" in ai_provider else ("openai/gpt-oss-120b" if "Groq" in ai_provider else "deepseek-chat")
                                client = OpenAI(api_key=ai_api_key, base_url=b_url)

                                daily_tot = daily_summary.groupby('当天日期', as_index=False).agg(下载=('下载','sum'), 首充=('首充','sum'), 大首充=('大首充','sum'), 一单=('一单','sum'), 三充=('三充','sum'), 大三充=('大三充','sum'), 客损=('客损','sum'), 资源费=('资源费','sum')).sort_values('当天日期', ascending=False)
                                daily_tot['粉单价'] = (daily_tot['资源费'] / daily_tot['下载'].replace(0, pd.NA)).fillna(0).round(2)
                                daily_tot['三单客损'] = (daily_tot['客损'] / daily_tot['三充'].replace(0, pd.NA)).fillna(0).round(0).astype(int)
                                daily_tot['倍数'] = (daily_tot['客损'] / daily_tot['资源费'].replace(0, pd.NA)).fillna(0).round(1)

                                all_ch_tot = daily_summary.groupby('channel', as_index=False).agg(下载=('下载','sum'), 首充=('首充','sum'), 大首充=('大首充','sum'), 三充=('三充','sum'), 大三充=('大三充','sum'), 客损=('客损','sum'), 资源费=('资源费','sum')).sort_values('客损', ascending=False)
                                all_ch_tot['粉单价'] = (all_ch_tot['资源费'] / all_ch_tot['下载'].replace(0, pd.NA)).fillna(0).round(2)
                                all_ch_tot['倍数'] = (all_ch_tot['客损'] / all_ch_tot['资源费'].replace(0, pd.NA)).fillna(0).round(1)

                                all_op_tot = daily_summary.groupby(['channel', 'operator_name', 'method'], as_index=False).agg(下载=('下载','sum'), 首充=('首充','sum'), 大首充=('大首充','sum'), 三充=('三充','sum'), 大三充=('大三充','sum'), 客损=('客损','sum'), 资源费=('资源费','sum')).sort_values('客损', ascending=False)
                                all_op_tot['粉单价'] = (all_op_tot['资源费'] / all_op_tot['下载'].replace(0, pd.NA)).fillna(0).round(2)
                                all_op_tot['三单客损'] = (all_op_tot['客损'] / all_op_tot['三充'].replace(0, pd.NA)).fillna(0).round(0).astype(int)
                                all_op_tot['倍数'] = (all_op_tot['客损'] / all_op_tot['资源费'].replace(0, pd.NA)).fillna(0).round(1)

                                mem_text = "\n".join([f"{idx+1}. {m['rule_text']}" for idx, m in enumerate(memories)]) if memories else "暂无额外经验"
                                sys_instruction = f"你是拥有全库数据权限的专业渠道投放数据分析师。公式：粉单价(下载单价)=资源费/下载(2位小数)，预估资源倍数=客损/资源费(1位小数)，三单客损=客损/三充(取整)，大首充/大三充指年龄大于23岁(24岁及以上)。\n【全团队共同灌输的核心业务经验】：\n{mem_text}"
                                ctx = f"当前北京时间：{bj_clock_str}\n【全库每日大盘汇总】：\n{daily_tot.to_csv(index=False)}\n【全库渠道汇总】：\n{all_ch_tot.to_csv(index=False)}\n【全库打手姿势前150】：\n{all_op_tot.head(150).to_csv(index=False)}"

                                res = client.chat.completions.create(model=m_name, messages=[{"role": "system", "content": sys_instruction}, {"role": "user", "content": f"{ctx}\n\n问题：{prompt}"}])
                                reply = res.choices[0].message.content
                                st.write(reply)
                                st.session_state.messages.append({"role": "assistant", "content": reply})
                            except Exception as e:
                                st.error(f"调用出错：{e}")

    render_floating_ai_widget()
    st.components.v1.html("""
    <script>
    (function() {
        const doc = window.parent.document;
        setInterval(() => {
            const winMarker = doc.querySelector('.ai-win-anchor');
            if (winMarker) {
                const targetEl = winMarker.closest('div[data-testid="stElementContainer"]').nextElementSibling;
                if (targetEl && !targetEl.dataset.floatReady) {
                    targetEl.dataset.floatReady = "true";
                    const isBtnOnly = targetEl.querySelector('button') && !targetEl.querySelector('textarea');
                    if (isBtnOnly) {
                        Object.assign(targetEl.style, {
                            position: "fixed", bottom: "110px", right: "24px", zIndex: "99999", width: "auto"
                        });
                    } else {
                        Object.assign(targetEl.style, {
                            position: "fixed", bottom: "110px", right: "24px", zIndex: "99999",
                            width: "420px", height: "480px", minWidth: "320px", minHeight: "360px",
                            maxWidth: "95vw", maxHeight: "90vh", backgroundColor: "#ffffff",
                            borderRadius: "12px", boxShadow: "0 10px 35px rgba(0,0,0,0.22)",
                            overflow: "hidden", paddingTop: "14px"
                        });
                        const syncInnerHeight = (boxHeight) => {
                            targetEl.querySelectorAll('div').forEach(d => {
                                if (d.style && d.style.height && d.style.height.includes('px') && parseInt(d.style.height) >= 200 && d !== targetEl) {
                                    const targetH = Math.max(150, boxHeight - 175);
                                    d.style.height = targetH + "px"; d.style.maxHeight = targetH + "px";
                                }
                            });
                        };
                        syncInnerHeight(480);
                        const resizeHandle = doc.createElement('div');
                        resizeHandle.innerHTML = '↖';
                        Object.assign(resizeHandle.style, {
                            position: 'absolute', top: '2px', left: '4px', width: '24px', height: '24px',
                            cursor: 'nwse-resize', color: '#1f77b4', fontWeight: 'bold', fontSize: '16px',
                            display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: '10', userSelect: 'none'
                        });
                        targetEl.appendChild(resizeHandle);
                        let resizing = false, rStartX, rStartY, rOrigW, rOrigH, rOrigLeft, rOrigTop;
                        resizeHandle.addEventListener("mousedown", (e) => {
                            resizing = true; const rect = targetEl.getBoundingClientRect();
                            targetEl.style.left = rect.left + "px"; targetEl.style.top = rect.top + "px";
                            targetEl.style.right = "auto"; targetEl.style.bottom = "auto";
                            rStartX = e.clientX; rStartY = e.clientY; rOrigW = rect.width; rOrigH = rect.height;
                            rOrigLeft = rect.left; rOrigTop = rect.top; e.preventDefault(); e.stopPropagation();
                        });
                        const headerBar = targetEl.querySelector('div[data-testid="stHorizontalBlock"]');
                        let dragging = false, sx, sy, ol, ot;
                        if (headerBar) {
                            headerBar.style.cursor = "move";
                            headerBar.addEventListener("mousedown", (e) => {
                                if (e.target.closest("button")) return;
                                dragging = true; const r = targetEl.getBoundingClientRect();
                                targetEl.style.left = r.left + "px"; targetEl.style.top = r.top + "px";
                                targetEl.style.right = "auto"; targetEl.style.bottom = "auto";
                                sx = e.clientX; sy = e.clientY; ol = r.left; ot = r.top; e.preventDefault();
                            });
                        }
                        doc.addEventListener("mousemove", (e) => {
                            if (resizing) {
                                const newW = Math.max(320, rOrigW + (rStartX - e.clientX));
                                const newH = Math.max(360, rOrigH + (rStartY - e.clientY));
                                targetEl.style.width = newW + "px"; targetEl.style.height = newH + "px";
                                targetEl.style.left = (rOrigLeft - (newW - rOrigW)) + "px";
                                targetEl.style.top = (rOrigTop - (newH - rOrigH)) + "px";
                                syncInnerHeight(newH);
                            } else if (dragging) {
                                targetEl.style.left = (ol + e.clientX - sx) + "px";
                                targetEl.style.top = (ot + e.clientY - sy) + "px";
                            }
                        });
                        doc.addEventListener("mouseup", () => { resizing = false; dragging = false; });
                    }
                }
            }
        }, 300);
    })();
    </script>
    """, height=0, width=0)
