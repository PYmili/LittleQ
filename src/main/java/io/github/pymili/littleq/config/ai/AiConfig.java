package io.github.pymili.littleq.config.ai;

import lombok.RequiredArgsConstructor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * AI 配置类.
 * <p>
 * 配置 Spring AI 的 ChatClient Bean，设置默认系统提示词.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Configuration
@RequiredArgsConstructor
public class AiConfig {

    /**
     * AI 提示词配置.
     */
    public final AiPrompts aiPrompts;

    /**
     * 创建 ChatClient Bean.
     *
     * @param chatModel OpenAI 兼容的聊天模型
     * @return 配置好的 ChatClient 实例
     */
    @Bean
    public ChatClient chatClient(OpenAiChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem(aiPrompts.getSystemPromptContext())
                .build();
    }

}