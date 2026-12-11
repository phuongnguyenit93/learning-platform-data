# Nhận diện giới hạn của phân tích tĩnh đối với phụ thuộc ẩn

Phân tích tĩnh (static analysis) giúp phát hiện nhiều quan hệ phụ thuộc mà không cần chạy ứng dụng. Công cụ có thể tìm import, lời gọi phương thức, kiểu dữ liệu được chia sẻ, dependency trong build file, vòng phụ thuộc package hoặc vi phạm quy tắc kiến trúc. Những tín hiệu này rất hữu ích khi đánh giá liên kết giữa các thành phần.

Tuy nhiên, một hệ thống có thể phụ thuộc vào thành phần khác mà mã nguồn không thể hiện bằng một lời gọi trực tiếp. Dependency có thể được chọn qua reflection, dependency injection, cấu hình, tên class trong file, service locator, plugin, dữ liệu runtime, database dùng chung, message broker hoặc một giả định về thứ tự thời gian. Một số phụ thuộc chỉ xuất hiện khi chạy với profile, tenant, feature flag hoặc dữ liệu cụ thể.

**Phân tích tĩnh chỉ quan sát được những quan hệ có thể suy ra từ mã nguồn và các đầu vào mà công cụ hiểu; nó không chứng minh toàn bộ hành vi runtime hay loại bỏ mọi phụ thuộc ẩn.** Bài học này giúp nhận diện những gì static analysis có thể và không thể kết luận, hiểu false positive và false negative, kết hợp phân tích tĩnh với kiểm thử và quan sát lúc chạy, rồi xây quy trình bảo vệ ranh giới phù hợp cho module thiết kế phần mềm liên kết lỏng.

## 1. Phân tích tĩnh quan sát điều gì?

Phân tích tĩnh xem xét mã nguồn, bytecode, cấu hình hoặc đồ thị dependency mà không cần thực thi luồng nghiệp vụ thực tế. Tùy công cụ, nó có thể phát hiện:

- module A import package của module B;
- lớp A gọi phương thức của lớp B;
- một interface có nhiều implementation;
- dependency build trực tiếp hoặc bắc cầu;
- vòng phụ thuộc giữa package hoặc module;
- một lớp domain phụ thuộc framework;
- kiểu dữ liệu nội bộ bị đưa vào API công khai;
- quy tắc đặt package hoặc layering bị vi phạm;
- một dependency có phiên bản hoặc giấy phép không phù hợp.

Ví dụ, một architecture rule có thể cấm application layer import SDK thanh toán:

~~~java
@ArchTest
static final ArchRule applicationMustNotDependOnProviderSdk =
    noClasses()
        .that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAPackage("com.vendor.payment..");
~~~

Nếu mã nguồn application import một class trong SDK, quy tắc có thể phát hiện. Đây là kiểm tra hữu ích để giữ SDK ở integration boundary.

### 1.1. Đồ thị phụ thuộc tĩnh

Một mô hình phổ biến là đồ thị có hướng:

- node biểu diễn module, package, class hoặc artifact;
- edge biểu diễn quan hệ như import, gọi hàm, kế thừa, implement hoặc khai báo dependency.

~~~mermaid
flowchart LR
    A["Checkout Application"]
    P["Payment Port"]
    D["Provider Adapter"]
    S["Provider SDK"]
    A --> P
    D --> P
    D --> S
~~~

Đồ thị cho thấy Checkout phụ thuộc vào Payment Port, còn adapter phụ thuộc SDK. Nó giúp kiểm tra hướng phụ thuộc và phát hiện đường nối không mong muốn.

### 1.2. Đồ thị tĩnh không phải đồ thị runtime hoàn chỉnh

Đồ thị runtime có thể khác vì:

- implementation được chọn theo cấu hình;
- class được nạp bằng reflection;
- plugin được phát hiện từ thư mục hoặc registry;
- lời gọi được định tuyến qua proxy;
- một message kích hoạt consumer ở tiến trình khác;
- dữ liệu quyết định module hoặc tenant nào được gọi;
- một service bên ngoài chỉ được gọi trong điều kiện hiếm.

Vì vậy, kết quả static analysis là một mô hình xấp xỉ của các quan hệ có thể suy ra, không phải bằng chứng rằng mọi đường thực thi đã được tìm thấy.

## 2. Phụ thuộc tường minh và phụ thuộc ẩn

Phụ thuộc tường minh xuất hiện trong cấu trúc mã hoặc chữ ký phương thức. Phụ thuộc ẩn tồn tại trong hành vi, cấu hình hoặc tài nguyên mà caller cần biết để hoạt động nhưng không thể nhìn thấy trực tiếp từ API của nó.

### 2.1. Phụ thuộc tường minh

Ví dụ:

~~~java
public class CheckoutService {
    private final PaymentGateway paymentGateway;

    public CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }
}
~~~

Dependency được khai báo trong constructor. Người đọc và công cụ phân tích có thể suy ra CheckoutService cần PaymentGateway.

### 2.2. Phụ thuộc ẩn qua Service Locator

~~~java
public class CheckoutService {
    public void checkout(Order order) {
        PaymentGateway gateway =
            ServiceRegistry.get(PaymentGateway.class);
        gateway.capture(order.payment());
    }
}
~~~

Constructor không thể hiện PaymentGateway. Nếu công cụ không hiểu ServiceRegistry hoặc không theo được registry, đồ thị phụ thuộc sẽ thiếu edge từ CheckoutService đến PaymentGateway.

Một quy tắc tìm lời gọi ServiceRegistry có thể phát hiện điểm tra cứu, nhưng không nhất thiết biết implementation thực tế nào sẽ được trả về.

### 2.3. Phụ thuộc qua cấu hình

~~~yaml
payment:
  adapter-class: com.example.payment.ProviderPaymentAdapter
~~~

~~~java
Class<?> type = Class.forName(properties.adapterClass());
Object adapter = type.getDeclaredConstructor().newInstance();
~~~

Tên class được lấy từ cấu hình. Một công cụ chỉ phân tích mã nguồn có thể thấy reflection nhưng không biết giá trị class trong production, hoặc chỉ biết giá trị của một file cấu hình được cung cấp.

### 2.4. Phụ thuộc qua dữ liệu

Một service có thể đọc trường provider_code trong database rồi chọn handler:

~~~java
String provider = accountRepository.providerCode(accountId);
PaymentHandler handler = handlers.get(provider);
handler.capture(request);
~~~

Quan hệ phụ thuộc phụ thuộc dữ liệu đang lưu. Nếu database chứa một provider code không được đăng ký hoặc một handler chỉ có ở production, phân tích tĩnh khó chứng minh đường đi thực tế.

## 3. Những giới hạn quan trọng của static analysis

Không phải mọi công cụ có cùng năng lực. Một compiler, dependency scanner, architecture test, call graph analyzer và security analyzer có thể quan sát những loại thông tin khác nhau. Cần hiểu phạm vi trước khi diễn giải kết quả.

### 3.1. Reflection và dynamic class loading

Reflection cho phép chương trình tìm class, constructor hoặc method khi chạy. Tên class có thể đến từ:

- file properties hoặc YAML;
- database;
- environment variable;
- plugin descriptor;
- tên module;
- dữ liệu do người dùng hoặc tenant cung cấp.

Một công cụ có thể phát hiện lời gọi Class.forName, nhưng không nhất thiết biết mọi class name có thể được đưa vào. Call graph có thể thiếu edge hoặc tạo quá nhiều edge giả định.

### 3.2. Dependency Injection và container

Với Spring hoặc một DI container khác, quan hệ giữa interface và implementation có thể được tạo bởi:

- component scanning;
- @Bean configuration;
- @Profile;
- @Conditional;
- @Qualifier;
- factory method;
- auto-configuration;
- configuration import;
- runtime property.

Một công cụ hiểu annotation có thể suy ra nhiều wiring tĩnh. Nhưng lựa chọn cuối cùng có thể thay đổi theo profile, classpath, property hoặc environment. Nếu công cụ chỉ phân tích một tập cấu hình, kết luận chỉ đúng với tập đó.

### 3.3. Proxy và dynamic dispatch

Một lời gọi qua interface không xác định duy nhất implementation:

~~~java
PaymentPort paymentPort;
paymentPort.capture(request);
~~~

Implementation có thể là adapter thật, fake, decorator, proxy transaction hoặc proxy bảo mật. Static analysis có thể tìm các lớp implement interface nhưng không luôn biết bean nào được chọn trong context đang chạy.

Dynamic dispatch, inheritance, generics và method reference cũng có thể làm call graph phức tạp. Công cụ có thể bỏ sót một đường gọi hoặc giả định nhiều đường không thực sự xảy ra.

### 3.4. Cấu hình môi trường và feature flags

Một service có thể gọi Provider A ở staging nhưng Provider B ở production. Feature flag có thể kích hoạt đường code chỉ với một nhóm tenant. Một biến môi trường có thể thay đổi endpoint hoặc bật adapter.

Phân tích trên source tree không thể tự biết mọi giá trị runtime. Nếu không cung cấp cấu hình thực tế, công cụ chỉ có thể báo những lựa chọn tiềm năng.

### 3.5. Plugin và extension được nạp sau

Ứng dụng có thể phát hiện plugin từ thư mục, ServiceLoader, module path hoặc registry. Plugin mới được cài sau khi build, không có trong source tree mà static analyzer đang quét.

Do đó, đồ thị dependency build-time không thể hiện đầy đủ các thành phần có thể tham gia lúc chạy.

### 3.6. Giao tiếp qua mạng và message broker

Static analysis của repository Order có thể thấy code publish OrderConfirmed. Nó có thể không biết tất cả consumer ở repository khác, hệ thống đối tác hoặc worker được triển khai riêng.

Một message topic, HTTP endpoint hoặc webhook là hợp đồng giao tiếp. Quan hệ giữa producer và consumer thường cần được tìm từ schema registry, API catalog, deployment config, tracing hoặc contract tests.

### 3.7. Database và shared schema

Một dịch vụ có thể không import mã nguồn của dịch vụ khác nhưng vẫn query trực tiếp bảng do dịch vụ đó sở hữu. Static analysis có thể tìm SQL literal trong repository, nhưng khó thấy:

- SQL được tạo động;
- stored procedure hoặc view;
- truy vấn trong migration hoặc job ngoài repository;
- consumer dùng BI tool;
- truy vấn do ORM sinh;
- phụ thuộc ngữ nghĩa vào một cột hoặc trạng thái.

Phụ thuộc dữ liệu có thể tồn tại mà không có import hay lời gọi code trực tiếp.

### 3.8. Thứ tự thời gian và lifecycle

Một thành phần có thể giả định:

- một job khác đã chạy trước;
- cache đã được warm;
- một message đã được xử lý;
- database đã hoàn tất migration;
- một singleton đã được khởi tạo;
- một listener đã đăng ký;
- một trạng thái đã được cập nhật trước khi gọi.

Đây là temporal coupling. Static analysis có thể tìm một số lời gọi hoặc callback, nhưng khó chứng minh toàn bộ thứ tự trong hệ thống bất đồng bộ, đa luồng và phân tán.

### 3.9. Tài nguyên và trạng thái bên ngoài

Phụ thuộc có thể nằm ở:

- file path;
- port mạng;
- biến môi trường;
- secret manager;
- cloud bucket;
- queue;
- clock;
- random seed;
- process singleton;
- giới hạn rate của provider.

Một công cụ phân tích import không thể xác định mọi quan hệ chia sẻ tài nguyên hoặc vòng đời.

### 3.10. Code sinh tự động và native boundary

Generated code, annotation processor, bytecode weaving, JNI, native library và code được tải động có thể tạo quan hệ không hiện rõ trong source file đang đọc. Cần phân tích artifact đã build và cấu hình tương ứng nếu các đường này quan trọng.

## 4. False negative: phụ thuộc có thật nhưng công cụ không phát hiện

False negative xảy ra khi một phụ thuộc hoặc vi phạm tồn tại nhưng công cụ không báo.

### 4.1. Reflection được cấu hình ngoài source

Nếu class name được lấy từ production secret/config store, analyzer không có giá trị đó sẽ không biết implementation thực tế.

### 4.2. SQL động

~~~java
String sql = "select * from " + tableName
    + " where account_id = ?";
entityManager.createNativeQuery(sql);
~~~

Nếu tableName đến từ cấu hình hoặc metadata, tìm kiếm văn bản đơn giản có thể không nhận diện bảng phụ thuộc.

### 4.3. Consumer nằm ở repository khác

Producer publish một event, nhưng consumer nằm trong repository khác hoặc do đối tác quản lý. Phân tích một repository không thể kết luận không có consumer.

### 4.4. Dependency qua dữ liệu

Một trường status hoặc provider_code có thể kích hoạt hành vi trong service khác. Không có lời gọi trực tiếp để công cụ nối hai module.

### 4.5. Phụ thuộc thời gian

Một job chỉ hoạt động sau khi cache được nạp hoặc migration hoàn tất. Call graph có thể cho thấy hai hàm nhưng không chứng minh thứ tự vận hành thực tế.

### 4.6. Phụ thuộc chỉ xuất hiện ở production

Một feature flag, profile hoặc tenant chỉ tồn tại trong production có thể kích hoạt đường code không được chạy trong test. Static analysis vẫn có thể bỏ sót cấu hình thực tế nếu đầu vào không đầy đủ.

**Hệ quả:** kết quả không có cảnh báo không chứng minh rằng không tồn tại phụ thuộc ẩn. Cần xác định phạm vi mã, cấu hình và hệ thống mà công cụ đã quan sát.

## 5. False positive: công cụ báo phụ thuộc nhưng rủi ro thực tế thấp

False positive xảy ra khi công cụ báo một quan hệ có vẻ vi phạm nhưng quan hệ đó không tạo ra coupling có ý nghĩa hoặc đã được giới hạn có chủ đích.

### 5.1. Test code phụ thuộc implementation

Test có thể import adapter cụ thể để kiểm tra mapping. Nếu quy tắc kiến trúc áp dụng đồng nhất cho production và test, nó có thể báo test vi phạm layering.

Giải pháp là định nghĩa phạm vi rule rõ ràng, phân biệt source set production và test.

### 5.2. Generated code hoặc framework proxy

Generated code có thể import framework hoặc lớp hạ tầng theo yêu cầu của toolchain. Nếu nó không thuộc source do nhóm quản lý, cảnh báo có thể không phản ánh ranh giới nghiệp vụ.

Có thể loại trừ generated package có chủ đích, nhưng cần tránh exclude quá rộng khiến vi phạm thật bị che.

### 5.3. Phụ thuộc một chiều được phép

Adapter được phép phụ thuộc port do application sở hữu. Một rule đơn giản có thể báo dependency vì thấy package import, dù hướng phụ thuộc đó là thiết kế mong muốn.

Rule cần kiểm tra hướng và chủ sở hữu abstraction, không chỉ số lượng import.

### 5.4. Dependency chỉ dùng trong composition root

Composition root được phép biết implementation cụ thể để lắp ráp. Nếu công cụ cấm toàn bộ application package import infrastructure, cần phân biệt bootstrap/configuration khỏi logic nghiệp vụ.

### 5.5. Không loại bỏ cảnh báo mà không lưu lý do

Suppress warning có thể cần thiết, nhưng nên có:

- lý do cụ thể;
- phạm vi hẹp;
- người hoặc nhóm chịu trách nhiệm;
- thời hạn xem xét nếu là ngoại lệ tạm thời;
- test hoặc bằng chứng thay thế khi phù hợp.

Suppress toàn package hoặc toàn module làm giảm giá trị của static analysis.

## 6. Phân biệt loại công cụ và giới hạn của chúng

Tên gọi static analysis bao gồm nhiều kỹ thuật. Cần hiểu công cụ nào đang đo loại phụ thuộc nào.

| Loại công cụ | Có thể phát hiện tốt | Khó kết luận |
|---|---|---|
| Compiler/type checker | Kiểu không hợp lệ, method/interface mismatch | Hành vi runtime qua cấu hình động |
| Import/package analyzer | Quan hệ import và package | Reflection, SQL động, message consumer ngoài repo |
| Dependency/build analyzer | Dependency trực tiếp và bắc cầu trong build graph | Dependency được tải sau khi build |
| Call graph analyzer | Một số đường gọi tĩnh | Dynamic dispatch, reflection, plugin, điều kiện runtime |
| Architecture test | Quy tắc package/layer/module đã định nghĩa | Phụ thuộc dữ liệu, tài nguyên và vận hành |
| Security/static code scanner | Một số pattern nguy hiểm và luồng dữ liệu | Mọi trạng thái thực tế và mọi đường tích hợp |
| Bytecode analyzer | Quan hệ trong artifact đã compile | Cấu hình và plugin chưa được nạp |

### 6.1. Compiler không phải architecture reviewer

Code compile thành công chỉ chứng minh những ràng buộc kiểu và cú pháp mà compiler kiểm tra đã thỏa mãn. Nó không chứng minh:

- module có trách nhiệm đúng;
- abstraction thuộc đúng phía;
- không có shared database coupling;
- API không rò rỉ chi tiết provider;
- test độc lập;
- service có thể triển khai riêng;
- lỗi dependency được cô lập.

### 6.2. Dependency tree không phải dependency semantics

Build tool có thể cho biết module kéo theo thư viện nào. Nó không cho biết application đang dựa vào ý nghĩa nào của thư viện hoặc một exception cụ thể có lan vào domain không, trừ khi có thêm phân tích mã hoặc quy tắc.

### 6.3. Architecture test chỉ kiểm tra rule đã viết

Nếu nhóm chỉ viết rule cấm import package, công cụ không tự phát hiện shared state, event contract hoặc phụ thuộc thời gian. Rule không tồn tại thì vi phạm đó không được kiểm tra.

Hãy xem mỗi rule là một giả thuyết cần được xác định rõ: nó bảo vệ ranh giới nào, phạm vi nào và loại phụ thuộc nào?

## 7. Ví dụ: reflection làm mất dependency edge

Một service tạo handler dựa trên cấu hình:

~~~java
public class HandlerFactory {
    public Handler create(String className) {
        try {
            Class<?> type = Class.forName(className);
            return (Handler) type.getDeclaredConstructor().newInstance();
        } catch (ReflectiveOperationException e) {
            throw new HandlerConfigurationException(e);
        }
    }
}
~~~

Static analyzer thấy HandlerFactory gọi Class.forName, nhưng không biết class name sẽ là gì nếu giá trị nằm trong environment. Đồ thị có thể không có edge tới implementation thực tế.

### 7.1. Cải thiện bằng registry tường minh

Nếu tập implementation được biết trước, đăng ký chúng qua constructor:

~~~java
public class HandlerRegistry {
    private final Map<HandlerType, Handler> handlers;

    public HandlerRegistry(List<Handler> candidates) {
        this.handlers = candidates.stream()
            .collect(Collectors.toUnmodifiableMap(
                Handler::type,
                Function.identity()
            ));
    }

    public Handler get(HandlerType type) {
        Handler handler = handlers.get(type);
        if (handler == null) {
            throw new UnsupportedHandlerType(type);
        }
        return handler;
    }
}
~~~

Dependency graph trở nên rõ hơn. Công cụ có thể tìm các implementation Handler và nơi chúng được đăng ký.

### 7.2. Khi reflection vẫn cần thiết

Plugin architecture có thể cần tải class từ bên ngoài. Khi đó:

- giới hạn package hoặc nguồn plugin được phép;
- kiểm tra interface và capability lúc khởi động;
- ghi nhận plugin đã nạp;
- kiểm tra version tương thích;
- kiểm thử từng plugin trong môi trường phù hợp;
- không coi static analysis của core repository là bằng chứng đầy đủ.

Không phải mọi reflection đều sai. Vấn đề là quan hệ động phải được quản lý và quan sát.

## 8. Ví dụ: DI configuration khiến implementation thay đổi theo môi trường

Một ứng dụng Spring có:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    @Profile("sandbox")
    PaymentPort sandboxPaymentPort(SandboxClient client) {
        return new SandboxPaymentAdapter(client);
    }

    @Bean
    @Profile("production")
    PaymentPort productionPaymentPort(ProviderClient client) {
        return new ProviderPaymentAdapter(client);
    }
}
~~~

Phân tích tĩnh có thể thấy cả hai implementation và hai bean definition. Nó không nhất thiết biết profile nào đang hoạt động trong deployment cụ thể.

### 8.1. Cấu hình là một phần của dependency graph

Khi review, cần xem:

- profile đang bật;
- property và condition;
- component scan base package;
- @Import và auto-configuration;
- qualifier và primary bean;
- bean override trong test;
- config map hoặc environment thực tế.

Một báo cáo static analysis chỉ bao gồm source code nhưng bỏ qua cấu hình không thể kết luận implementation nào được dùng ở production.

### 8.2. Kiểm thử context theo cấu hình

Có thể tạo context test cho từng cấu hình quan trọng và xác nhận đúng một implementation được đăng ký:

~~~java
@SpringBootTest
@ActiveProfiles("sandbox")
class SandboxPaymentWiringTest {
    @Autowired
    PaymentPort paymentPort;

    @Test
    void selectsSandboxAdapter() {
        assertThat(paymentPort)
            .isInstanceOf(SandboxPaymentAdapter.class);
    }
}
~~~

Context test xác minh wiring trong cấu hình đã chọn. Nó vẫn không chứng minh mọi môi trường production có cùng giá trị; cần kiểm tra cấu hình triển khai tương ứng.

## 9. Phụ thuộc qua database và message không hiện trong call graph

Static call graph thường tập trung vào lời gọi trong một tiến trình. Trong kiến trúc phân tán, nhiều quan hệ cộng tác nằm ngoài call graph.

### 9.1. Shared database

Order Service có thể đọc trực tiếp bảng payment_transactions của Payment Service. Không có lời gọi Java tới Payment Service, nhưng Order vẫn phụ thuộc:

- tên bảng;
- cột và kiểu;
- ý nghĩa trạng thái;
- quan hệ dữ liệu;
- thời điểm commit;
- quy tắc migration.

Một analyzer tìm import không thể phát hiện phụ thuộc này. Cần bổ sung tìm kiếm SQL, kiểm tra ORM mapping, truy vấn runtime và quyền database.

### 9.2. Message broker

Producer publish OrderConfirmed. Consumer có thể nằm trong repository khác. Quan hệ producer-consumer cần được quản lý qua:

- event schema;
- topic/subscription catalog;
- consumer registry;
- contract test;
- telemetry hoặc broker metrics.

Tìm kiếm tên topic trong một repository không đủ để chứng minh không có consumer khác.

### 9.3. HTTP và webhook

Một service gọi URL lấy từ config hoặc gửi webhook cho đối tác. Call graph có thể thấy HTTP client nhưng không xác định đầy đủ hệ thống đích hoặc hợp đồng thực tế.

API catalog, OpenAPI spec, deployment config và integration tests cung cấp thêm bằng chứng.

### 9.4. Dữ liệu làm cầu nối giữa module

Hai module có thể dùng chung một enum hoặc status trong database để phối hợp. Static analysis có thể thấy enum nhưng không hiểu rằng một module dựa vào việc module kia cập nhật status trước.

Cần xem cả state transition, event và lifecycle contract.

## 10. Phụ thuộc ẩn qua trạng thái và thời gian

Một thành phần có thể không gọi trực tiếp thành phần khác nhưng vẫn phụ thuộc trạng thái mà thành phần đó tạo ra.

### 10.1. Shared mutable state

Một singleton lưu currentTenant hoặc currentUser có thể tạo coupling giữa các request. Static analyzer có thể thấy field mutable, nhưng khó kết luận đầy đủ tác động khi chạy đa luồng.

Cần kết hợp:

- code review về scope và lifecycle;
- concurrency test;
- test chạy song song;
- runtime trace;
- kiểm tra thread-local hoặc context propagation.

### 10.2. Temporal coupling

Một job giả định cache đã được warm trước khi bắt đầu. Một consumer giả định migration đã hoàn tất. Một listener giả định subscription đã đăng ký.

Static analysis có thể tìm lệnh khởi tạo và lệnh sử dụng, nhưng không nhất thiết chứng minh được thứ tự trong scheduler, event loop hoặc hệ thống phân tán.

### 10.3. Phụ thuộc vào cache

Nếu một service chỉ hoạt động khi cache đã chứa dữ liệu từ một service khác, cache đang trở thành kênh cộng tác ngầm. Cần xác định:

- ai sở hữu dữ liệu cache;
- ai ghi và invalidation;
- cache miss có được xử lý không;
- dữ liệu stale có chấp nhận được không;
- startup có phụ thuộc warm-up không.

### 10.4. Phụ thuộc vào clock và random

Một logic phụ thuộc thời gian thực hoặc random global có thể khó tái hiện. Static analysis có thể tìm System.currentTimeMillis hoặc Random nhưng không tự chứng minh tất cả tác động. Inject Clock và random source làm dependency tường minh, đồng thời giúp test xác định.

## 11. Kết hợp static analysis với dynamic verification

Để hiểu dependency thực tế, cần nhiều nguồn bằng chứng. Không có một công cụ duy nhất bao phủ mọi loại phụ thuộc.

### 11.1. Unit test và integration test

Unit test kiểm tra hành vi của thành phần với dependency giả. Integration test xác nhận adapter, database, broker hoặc API thực sự tương tác đúng.

Chúng bổ sung cho static analysis bằng cách thực thi các đường đi đã chọn. Nhưng test chỉ kiểm tra input và cấu hình được bao phủ; test pass không chứng minh mọi đường runtime đều an toàn.

### 11.2. Contract test

Contract test xác nhận producer và consumer cùng hiểu một hợp đồng:

- schema và kiểu dữ liệu;
- trạng thái và ý nghĩa;
- lỗi;
- version;
- tính idempotent;
- quy tắc tương thích.

Đây là bằng chứng hữu ích cho phụ thuộc qua HTTP hoặc message broker mà call graph không thể nối trực tiếp.

### 11.3. Runtime tracing

Distributed tracing có thể cho thấy request đi qua những service nào, thời gian ở từng hop và dependency nào được gọi trong một luồng cụ thể.

Tracing chỉ quan sát các request đã chạy và được instrument. Nó có thể bỏ sót đường hiếm, job chưa chạy hoặc telemetry bị sampling.

### 11.4. Logs và metrics

Logs, metrics và audit records giúp phát hiện:

- provider nào thực sự được chọn;
- event nào được publish;
- consumer nào xử lý;
- retry và timeout;
- query hoặc endpoint được dùng;
- feature flag hoặc profile liên quan.

Không ghi secret hoặc payload nhạy cảm chỉ để tăng khả năng quan sát.

### 11.5. Fault injection

Fault injection làm dependency chậm, mất kết nối hoặc trả lỗi để xác nhận hệ thống có timeout, bulkhead, fallback và phục hồi đúng. Đây là cách kiểm tra tác động runtime mà static analysis không thể chứng minh.

Phạm vi thử nghiệm cần được kiểm soát, có giả thuyết, điều kiện dừng và môi trường phù hợp.

### 11.6. Kiểm tra cấu hình và deployment

Đọc cấu hình thật của môi trường, manifest, secret reference, feature flags và service discovery. Kiểm tra này bổ sung cho source analysis để xác định implementation, endpoint và dependency đang được bật.

## 12. Xây quy tắc architecture test có mục tiêu

Static analysis hiệu quả hơn khi rule phản ánh ranh giới cụ thể và có owner.

### 12.1. Cấm dependency hướng sai

Ví dụ:

~~~text
domain -> application: allowed
application -> domain: allowed
application -> infrastructure: forbidden
infrastructure -> application ports: allowed
domain -> Spring/JPA/provider SDK: forbidden
~~~

Sơ đồ phụ thuộc cần phù hợp kiến trúc thực tế; một số dự án có layering khác. Điều quan trọng là hướng phụ thuộc được định nghĩa và kiểm tra.

### 12.2. Kiểm tra package ownership

Có thể cấm module Order truy cập package repository nội bộ của Payment, hoặc cấm module khác import ORM entity của Payment.

Nếu cần dữ liệu, consumer sử dụng API hoặc event contract được công bố.

### 12.3. Kiểm tra dependency ngoài

Có thể kiểm tra:

- dependency version được phê duyệt;
- không có thư viện trùng hoặc xung đột;
- module nghiệp vụ không phụ thuộc SDK không cần thiết;
- dependency có license hoặc security policy phù hợp.

Các kiểm tra này quản lý dependency artifact, nhưng không thay thế review ngữ nghĩa API.

### 12.4. Quy tắc cần phạm vi rõ

Rule nên xác định:

- source set nào được phân tích;
- generated code có nằm trong phạm vi không;
- test package có ngoại lệ gì;
- module nào được phép phụ thuộc module nào;
- trường hợp nào cần suppress;
- ai chịu trách nhiệm xử lý vi phạm.

### 12.5. Không tạo rule quá rộng

Một rule cấm mọi import framework trong toàn bộ code có thể làm khó cả adapter và composition root, nơi framework dependency là hợp lệ. Hãy đặt rule theo layer và package ownership.

## 13. Quản lý cảnh báo và mức độ tin cậy

Kết quả static analysis là tín hiệu để điều tra, không phải phán quyết tự động về chất lượng thiết kế.

### 13.1. Phân loại cảnh báo

Có thể phân loại:

- vi phạm hướng phụ thuộc;
- phụ thuộc vòng;
- API làm lộ kiểu nội bộ;
- dependency build không mong muốn;
- reflection hoặc service locator;
- truy cập shared schema;
- dependency không được quản lý version;
- rule chưa đủ thông tin để kết luận.

### 13.2. Đánh giá mức độ rủi ro

Ưu tiên theo:

- phạm vi module bị ảnh hưởng;
- số consumer;
- khả năng thay đổi;
- mức độ quan trọng của capability;
- tác động khi runtime failure;
- dữ liệu hoặc quyền nhạy cảm;
- khả năng tái hiện và quan sát.

Một import đơn lẻ trong adapter có thể được chấp nhận; một phụ thuộc dữ liệu ẩn xuyên nhiều dịch vụ có thể rủi ro lớn hơn dù không xuất hiện trong import graph.

### 13.3. Lưu bằng chứng khi chấp nhận ngoại lệ

Nếu một dependency được cho phép:

- ghi lý do;
- xác định owner;
- nêu phạm vi;
- xác định cách kiểm thử thay thế;
- ghi thời hạn nếu là ngoại lệ tạm thời.

Không suppress chỉ để CI xanh mà không giải quyết nguyên nhân.

## 14. Ví dụ tổng hợp: static analysis không phát hiện shared schema coupling

Giả sử Order Service và Payment Service nằm trong hai repository riêng. Order không import package Payment và không gọi Payment API. Tuy nhiên, Order có truy vấn:

~~~sql
SELECT status, captured_at
FROM payment_transactions
WHERE order_id = :orderId
~~~

Một import analyzer có thể báo không có dependency giữa hai module. Nhưng Order phụ thuộc trực tiếp schema Payment.

### 14.1. Tác động ẩn

Nếu Payment đổi status từ chuỗi sang một bảng trạng thái chuẩn hóa, Order query có thể hỏng. Nếu ý nghĩa captured_at đổi, Order có thể xác nhận sai thời điểm thanh toán.

### 14.2. Bổ sung bằng chứng

- tìm SQL và ORM mapping trong repository;
- kiểm tra database permissions;
- quan sát query runtime theo role;
- tìm view và stored procedure;
- xem migration của Payment;
- kiểm tra consumer và batch job.

### 14.3. Thiết kế lại ranh giới

Payment sở hữu dữ liệu giao dịch và công bố PaymentCaptured hoặc query API. Order xử lý hợp đồng đó và lưu trạng thái Order của chính mình. Reporting có read model riêng.

Static rule có thể tiếp tục cấm Order import Payment persistence package, còn contract test và telemetry xác nhận giao tiếp dữ liệu.

## 15. Ví dụ tổng hợp: phụ thuộc qua Service Locator

Một static analyzer tìm thấy:

~~~java
public void createInvoice(Order order) {
    InvoiceNumberGenerator generator =
        AppBeans.get(InvoiceNumberGenerator.class);
    invoiceRepository.save(generator.generate(order));
}
~~~

Nếu AppBeans chỉ là wrapper quanh ApplicationContext, dependency thực tế bị ẩn.

### 15.1. Static analysis có thể làm gì?

- tìm lời gọi AppBeans.get;
- cấm package application sử dụng registry;
- liệt kê các class implement InvoiceNumberGenerator;
- phát hiện static access tới ApplicationContext.

### 15.2. Static analysis khó kết luận điều gì?

- bean nào được chọn theo profile đang chạy;
- factory có thay implementation theo tenant không;
- cấu hình production có bean override không;
- đường gọi có xảy ra trong mọi request hay chỉ một nhánh hiếm.

### 15.3. Làm dependency tường minh

~~~java
public class InvoiceService {
    private final InvoiceNumberGenerator generator;
    private final InvoiceRepository invoices;

    public InvoiceService(
            InvoiceNumberGenerator generator,
            InvoiceRepository invoices) {
        this.generator = generator;
        this.invoices = invoices;
    }
}
~~~

Constructor injection giúp dependency graph rõ hơn và dễ kiểm thử. Context test theo profile xác nhận implementation được chọn; runtime telemetry có thể xác nhận đường tích hợp thực tế.

## 16. Quy trình đánh giá giới hạn của static analysis

Khi review một kết quả hoặc thiết kế ranh giới, hãy:

1. **Xác định phạm vi công cụ:** source, bytecode, build graph, cấu hình hay chỉ một module?
2. **Xác định loại edge:** import, call, inheritance, bean wiring, data access hay message contract?
3. **Liệt kê đường động:** reflection, service locator, plugin, proxy, factory và dynamic dispatch.
4. **Kiểm tra cấu hình:** profile, property, environment, feature flag và deployment manifest.
5. **Kiểm tra ranh giới ngoài tiến trình:** HTTP, event, queue, database, file và cloud resource.
6. **Kiểm tra trạng thái và thời gian:** singleton, cache, clock, lifecycle, scheduler và ordering.
7. **Đánh giá false negative:** phụ thuộc nào công cụ có thể bỏ sót?
8. **Đánh giá false positive:** cảnh báo nào nằm trong ngoại lệ kiến trúc hợp lệ?
9. **Bổ sung kiểm thử:** architecture, contract, integration, concurrency và fault injection.
10. **Quan sát runtime:** tracing, metrics, logs và audit với phạm vi phù hợp.
11. **Ghi nhận ngoại lệ:** owner, lý do, phạm vi và thời hạn.
12. **Cập nhật rule:** thêm quy tắc có mục tiêu và giữ chi phí bảo trì hợp lý.

## 17. Checklist review

Trước khi kết luận một module không có phụ thuộc ẩn, hãy hỏi:

- [ ] Công cụ đã phân tích đủ module và source set?
- [ ] Có reflection hoặc dynamic class loading?
- [ ] Có Service Locator hoặc static bean lookup?
- [ ] DI wiring, profiles và conditions đã được xem xét?
- [ ] Có proxy, plugin hoặc implementation được nạp động?
- [ ] Có SQL động, ORM query, view hoặc stored procedure?
- [ ] Có shared database hoặc schema giữa các service?
- [ ] Có HTTP, webhook, event hoặc message consumer ngoài repository?
- [ ] Có phụ thuộc vào file, cache, queue, clock hoặc environment?
- [ ] Có shared mutable state hoặc temporal coupling?
- [ ] Rule có phân biệt production code, test code và generated code?
- [ ] False positive có được review và giải thích?
- [ ] False negative có được xem xét qua cấu hình và runtime evidence?
- [ ] Có architecture test cho ranh giới quan trọng?
- [ ] Có contract/integration test cho giao tiếp ngoài?
- [ ] Có tracing hoặc metrics cho dependency quan trọng?
- [ ] Kết luận có nêu rõ giới hạn của phạm vi phân tích?

## 18. Ghi nhớ

- Static analysis tìm được nhiều quan hệ tường minh nhưng không chứng minh toàn bộ dependency graph lúc chạy.
- Reflection, DI configuration, plugin, proxy, dynamic dispatch và environment có thể làm phụ thuộc khó suy ra.
- Database, message broker, HTTP, cache, file và temporal coupling có thể không xuất hiện trong import graph.
- False negative nghĩa là phụ thuộc thật bị bỏ sót; false positive nghĩa là cảnh báo không phản ánh vi phạm có ý nghĩa.
- Compiler, dependency scanner, call graph analyzer và architecture test kiểm tra các phạm vi khác nhau.
- Architecture rule chỉ bảo vệ điều đã được định nghĩa và cần có phạm vi rõ.
- Kết hợp static analysis với context test, contract test, integration test, tracing, metrics và fault injection.
- Không có cảnh báo không đồng nghĩa không có phụ thuộc ẩn; kết luận phải nêu phạm vi bằng chứng.

Static analysis là một lớp bảo vệ quan trọng cho ranh giới thiết kế, nhưng nó chỉ là một phần của bằng chứng. Khi nhóm kết hợp phân tích mã với cấu hình, kiểm thử hợp đồng và quan sát runtime, các phụ thuộc ẩn có cơ hội được phát hiện trước khi chúng gây tác động dây chuyền khi thay đổi hoặc vận hành.
