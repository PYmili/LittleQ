package io.github.pymili.littleq.ai;

import jakarta.annotation.PostConstruct;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.reflections.Reflections;
import org.reflections.scanners.Scanners;
import org.reflections.util.ClasspathHelper;
import org.reflections.util.ConfigurationBuilder;
import org.reflections.util.FilterBuilder;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collectors;

/**
 * AI 工具注册中心.
 * <p>
 * 负责扫描、注册和管理所有 AI 可调用的工具类.
 * 通过反射自动扫描指定包下带有 {@link Tool} 注解的方法，
 * 并将其所在类注册为可用工具.
 * </p>
 *
 * @author pymili
 * @since 1.0.0
 * @see Tool
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class ToolRegister {

    /**
     * Spring 应用上下文，用于获取 Bean 实例.
     */
    private final ApplicationContext applicationContext;

    /**
     * 工具注册表，存储已注册的工具实例.
     * <p>
     * Key: 类全限定名，Value: 工具实例
     * </p>
     */
    private static final Map<String, Object> TOOLS = new ConcurrentHashMap<>();

    /**
     * 初始化方法，在 Bean 创建后自动执行.
     * <p>
     * 扫描并注册默认包路径下的所有工具类.
     * </p>
     */
    @PostConstruct
    public void init() {
        registerByPackage("io.github.pymili.littleq.ai.tool");
    }

    /**
     * 注册工具实例.
     *
     * @param tool 工具实例
     * @return 如果之前已存在同名工具则返回 true，否则返回 false
     */
    public boolean register(Object tool) {
        if (tool == null) {
            return false;
        }
        return TOOLS.put(tool.getClass().getName(), tool) != null;
    }

    /**
     * 获取所有已注册的工具实例.
     *
     * @return 工具实例列表
     */
    public List<Object> getTools() {
        return TOOLS.values()
                .stream()
                .toList();
    }

    /**
     * 检查指定类型的工具是否已注册.
     *
     * @param clazz 工具类类型
     * @param <T>   工具类型
     * @return 如果已注册返回 true，否则返回 false
     */
    public <T> boolean exists(Class<T> clazz) {
        return TOOLS.containsKey(clazz.getName());
    }

    /**
     * 扫描并注册指定包下的所有工具类.
     * <p>
     * 使用 Reflections 库扫描指定包下所有带有 {@link Tool} 注解的方法，
     * 并将其所在类注册到工具注册表中.
     * </p>
     *
     * @param packageName 要扫描的包名
     */
    public void registerByPackage(String packageName) {
        // 获取当前线程的 ClassLoader
        ClassLoader classLoader = Thread.currentThread().getContextClassLoader();

        // 配置反射扫描器
        Reflections reflections = new Reflections(new ConfigurationBuilder()
                .setUrls(ClasspathHelper.forPackage(packageName, classLoader))
                .setScanners(Scanners.SubTypes, Scanners.MethodsAnnotated)
                .filterInputsBy(new FilterBuilder().includePackage(packageName)));

        // 获取所有带有 @Tool 注解的方法
        Set<Method> annotatedMethods = reflections.getMethodsAnnotatedWith(Tool.class);

        // 提取方法所在的类（去重）
        Set<Class<?>> toolClasses = annotatedMethods.stream()
                .map(Method::getDeclaringClass)
                .collect(Collectors.toSet());

        // 遍历并注册每个工具类
        for (Class<?> clazz : toolClasses) {
            // 跳过接口和抽象类
            if (clazz.isInterface() || Modifier.isAbstract(clazz.getModifiers())) {
                continue;
            }

            try {
                // 从 Spring 容器获取 Bean 实例并注册
                Object toolInstance = applicationContext.getBean(clazz);
                register(toolInstance);
                log.debug("成功注册工具类: {}", clazz.getName());
            } catch (Exception e) {
                log.error("注册工具类失败: {}", clazz.getName(), e);
            }
        }
    }

}
