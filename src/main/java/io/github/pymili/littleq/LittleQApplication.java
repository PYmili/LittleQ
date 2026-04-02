package io.github.pymili.littleq;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * LittleQ 应用程序入口类.
 * <p>
 * AI 助手后端服务，基于 Spring Boot 3 + Spring AI 构建.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 */
@SpringBootApplication
public class LittleQApplication {

    /**
     * 应用程序主入口.
     *
     * @param args 命令行参数
     */
    public static void main(String[] args) {
        SpringApplication.run(LittleQApplication.class, args);
    }

}