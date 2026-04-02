package io.github.pymili.littleq.config.ai;

import lombok.extern.slf4j.Slf4j;
import org.springframework.ai.util.ResourceUtils;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * AI 提示词配置类.
 * <p>
 * 用于加载和管理 AI 模型的系统提示词.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Slf4j
@Component
public class AiPrompts {

    /**
     * 系统提示词文件路径.
     */
    @Value("classpath:/prompts/system.md")
    private String systemPrompt;

    /**
     * 获取系统提示词内容.
     *
     * @return 系统提示词文本
     */
    public String getSystemPromptContext() {
        return ResourceUtils.getText(systemPrompt);
    }

}