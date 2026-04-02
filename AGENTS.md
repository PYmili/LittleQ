# AGENTS.md - LittleQ 项目指南

本文档为在此代码库中工作的 AI 编码代理提供指南。

## 项目概述

LittleQ 是一个基于 Spring Boot 3.5.12 和 Spring AI 1.1.3 的 Java 21 项目，使用 Maven 构建。

## 构建/测试/运行命令

### 构建
```bash
./mvnw clean install          # 完整构建（Windows 使用 mvnw.cmd）
./mvnw clean compile           # 仅编译
./mvnw clean package -DskipTests  # 打包并跳过测试
```

### 运行
```bash
./mvnw spring-boot:run                     # 使用默认配置运行
./mvnw spring-boot:run -Dspring.profiles.active=local  # 使用 local 配置运行
```

### 测试
```bash
./mvnw test                              # 运行所有测试
./mvnw test -Dtest=LittleQApplicationTests  # 运行单个测试类
./mvnw test -Dtest=LittleQApplicationTests#contextLoads  # 运行单个测试方法
./mvnw test -Dtest="*Controller*"         # 按模式匹配运行测试
```

### 代码检查
```bash
./mvnw verify                            # 运行所有检查（包括测试）
./mvnw spotless:check                    # 格式检查（如配置了 Spotless）
```

## 项目结构

```
src/main/java/io/github/pymili/littleq/
├── LittleQApplication.java    # 应用入口
├── config/                     # 配置类
│   └── ai/                     # AI 相关配置
├── controller/                 # REST 控制器
│   └── ai/                     # AI 相关控制器
├── service/                    # 业务服务层
├── repository/                # 数据访问层
├── domain/                     # 领域模型
├── dto/                        # 数据传输对象
└── util/                       # 工具类

src/main/resources/
├── application.yaml            # 主配置
└── application-local.yaml      # 本地环境配置

src/test/java/io/github/pymili/littleq/
└── (镜像 main 目录结构)
```

## 代码风格指南

### 命名约定

- **类名**: PascalCase，如 `MarketService`、`ChatController`
- **方法/字段**: camelCase，如 `findById`、`marketRepository`
- **常量**: UPPER_SNAKE_CASE，如 `MAX_PAGE_SIZE`
- **包名**: 小写，如 `io.github.pymili.littleq.service`

### 导入规范

```java
// 导入顺序（按组分隔，组间空一行）
// 1. java.* 标准库
// 2. javax.* / jakarta.*
// 3. 第三方库（org.springframework, lombok 等）
// 4. 本项目包

import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.*;

import lombok.RequiredArgsConstructor;

import io.github.pymili.littleq.domain.Market;
```

### 类型与不可变性

```java
// 优先使用 record 定义不可变 DTO
public record MarketResponse(Long id, String name, MarketStatus status) {
    static MarketResponse from(Market market) {
        return new MarketResponse(market.getId(), market.getName(), market.getStatus());
    }
}

// 实体类使用 final 字段和构造函数注入
public class Market {
    private final Long id;
    private final String name;
    // 仅 getter，无 setter
}
```

### Optional 使用

```java
// find* 方法返回 Optional
Optional<Market> market = marketRepository.findById(id);

// 使用 map/flatMap 链式处理
return market
    .map(MarketResponse::from)
    .orElseThrow(() -> new EntityNotFoundException("Market not found: " + id));
```

### 异常处理

```java
// 创建领域特定异常
public class EntityNotFoundException extends RuntimeException {
    public EntityNotFoundException(String message) {
        super(message);
    }
}

// 全局异常处理
@ControllerAdvice
public class GlobalExceptionHandler {
    @ExceptionHandler(EntityNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(EntityNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(ApiError.of(ex.getMessage()));
    }
}
```

### 日志规范

```java
private static final Logger log = LoggerFactory.getLogger(MarketService.class);

// 使用结构化日志格式
log.info("fetch_market id={}", id);
log.error("failed_create_market name={}", request.name(), ex);

// 避免字符串拼接
// 错误: log.info("Processing market: " + id);
// 正确: log.info("Processing market: {}", id);
```

### REST API 设计

```java
@RestController
@RequestMapping("/api/markets")
@RequiredArgsConstructor
public class MarketController {
    private final MarketService marketService;

    @GetMapping
    public ResponseEntity<Page<MarketResponse>> list(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        Page<Market> markets = marketService.list(PageRequest.of(page, size));
        return ResponseEntity.ok(markets.map(MarketResponse::from));
    }

    @PostMapping
    public ResponseEntity<MarketResponse> create(@Valid @RequestBody CreateMarketRequest request) {
        Market market = marketService.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(MarketResponse.from(market));
    }
}
```

### 依赖注入

```java
// 推荐：构造函数注入（使用 Lombok）
@Service
@RequiredArgsConstructor
public class MarketService {
    private final MarketRepository marketRepository;
    private final NotificationService notificationService;
}

// 避免字段注入
// 错误: @Autowired private MarketRepository marketRepository;
```

### 空值处理

- 方法参数使用 `@NonNull` 注解（必要时）
- 输入验证使用 Bean Validation：`@NotNull`、`@NotBlank`、`@Size` 等
- 避免返回 null，使用 `Optional` 或空集合

```java
public record CreateMarketRequest(
    @NotBlank @Size(max = 200) String name,
    @NotNull @FutureOrPresent Instant endDate
) {}
```

## Spring AI 特定指南

### ChatClient 使用

```java
@Service
@RequiredArgsConstructor
public class ChatService {
    private final ChatClient chatClient;

    public String chat(String userMessage) {
        return chatClient.prompt()
            .user(userMessage)
            .call()
            .content();
    }
}
```

### 配置管理

- 敏感配置（API Key 等）通过 `.env` 文件管理
- 使用 `application-local.yaml` 进行本地开发配置
- 生产配置使用环境变量注入

## 测试规范

```java
@SpringBootTest
class MarketServiceTest {
    @MockBean
    private MarketRepository marketRepository;

    @Autowired
    private MarketService marketService;

    @Test
    void shouldThrowWhenMarketNotFound() {
        when(marketRepository.findById(1L)).thenReturn(Optional.empty());

        assertThatThrownBy(() -> marketService.getById(1L))
            .isInstanceOf(EntityNotFoundException.class)
            .hasMessageContaining("Market not found");
    }
}
```

- 使用 JUnit 5 + AssertJ 进行断言
- 使用 Mockito 进行模拟
- 测试方法命名：`should[ExpectedBehavior]When[Condition]`

## 注意事项

1. **不要添加注释**：代码应该自解释，仅在必要时添加注释
2. **保持方法简短**：每个方法只做一件事
3. **早期返回**：减少嵌套层级
4. **避免魔法数字**：使用命名常量
5. **使用 Lombok**：减少样板代码（`@Data`、`@RequiredArgsConstructor` 等）