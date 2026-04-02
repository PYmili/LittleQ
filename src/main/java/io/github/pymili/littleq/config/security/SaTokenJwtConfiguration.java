package io.github.pymili.littleq.config.security;

import cn.dev33.satoken.jwt.StpLogicJwtForSimple;
import cn.dev33.satoken.stp.StpLogic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Sa-Token JWT 配置类.
 * <p>
 * 配置 Sa-Token 使用 JWT 模式进行认证.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@Configuration
public class SaTokenJwtConfiguration {

    /**
     * 创建 StpLogic Bean，使用 JWT 简单模式.
     *
     * @return JWT 模式的 StpLogic 实例
     */
    @Bean
    public StpLogic getStpLogicJwt() {
        return new StpLogicJwtForSimple();
    }

}