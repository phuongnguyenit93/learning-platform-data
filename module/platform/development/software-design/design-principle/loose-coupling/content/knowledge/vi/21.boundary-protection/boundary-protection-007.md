# Kết hợp kiểm tra build với đánh giá hợp đồng hành vi

## Mục tiêu

Một thay đổi có thể biên dịch thành công nhưng vẫn làm hỏng thành phần đang sử dụng nó. Ngược lại, một hợp đồng API có thể được kiểm tra đúng trong môi trường test nhưng artifact không build được hoặc thiếu cấu hình cần thiết để chạy. Vì vậy, kiểm tra build và đánh giá hợp đồng hành vi cần được kết hợp thành các lớp kiểm soát bổ sung cho nhau.

**Kiểm tra build** xác nhận mã nguồn và phụ thuộc có thể được biên dịch, đóng gói và vượt qua các kiểm tra cấu trúc cần thiết. **Đánh giá hợp đồng hành vi** xác nhận thành phần vẫn cộng tác đúng với consumer qua API, message, event hoặc port đã công bố. Một bên tập trung vào tính hợp lệ của artifact và cấu trúc mã; bên còn lại tập trung vào điều consumer quan sát và dựa vào.

Trong thiết kế liên kết lỏng, hợp đồng cộng tác rõ ràng giúp một thành phần thay đổi mà ít gây tác động dây chuyền. Build check phát hiện lỗi trong chính thành phần; contract check phát hiện thay đổi làm lệch cam kết giữa các thành phần. Kết hợp hai lớp này trong CI giúp phát hiện vấn đề trước khi phát hành và hỗ trợ triển khai độc lập.

Sau bài học, bạn có thể:

- Phân biệt build check, kiểm thử cấu trúc và đánh giá hợp đồng hành vi.
- Giải thích vì sao build thành công không chứng minh tương thích với consumer.
- Xác định những hành vi và dữ liệu cần được bảo vệ trong contract.
- Kết hợp compile, package, static analysis và architecture test với consumer/provider contract test.
- Thiết kế pipeline CI kiểm tra cả thay đổi nội bộ và tương thích giữa phiên bản.
- Quản lý contract artifact, provider state, ma trận phiên bản và deprecation.
- Đặt quality gate theo rủi ro mà không biến pipeline thành một chuỗi kiểm thử trùng lặp.

## 1. Hai câu hỏi khác nhau cần được trả lời

Build check và contract evaluation thường chạy trong cùng pipeline, nhưng chúng trả lời hai câu hỏi riêng.

| Lớp kiểm tra | Câu hỏi | Ví dụ lỗi được phát hiện |
|---|---|---|
| Compile/build | Mã nguồn có biên dịch và resolve dependency được không? | Sai kiểu, thiếu class, dependency không tồn tại |
| Package/artifact | Artifact có được đóng gói đúng và chứa tài nguyên cần thiết không? | Thiếu file cấu hình, resource hoặc generated class |
| Static/architecture check | Mã có tuân thủ quy tắc cấu trúc không? | Domain import Spring, module gọi ngược vào adapter |
| Unit test | Logic riêng của thành phần có đúng không? | Tính tổng tiền sai, trạng thái đơn không hợp lệ |
| Contract test | Provider có đáp ứng điều consumer dựa vào không? | Field bị bỏ, status đổi, event sai ngữ nghĩa |
| Integration test | Adapter có kết nối đúng với hạ tầng không? | Mapping JPA lỗi, broker serialization sai |
| End-to-end test | Luồng nghiệp vụ qua nhiều thành phần có hoàn tất không? | Checkout không thể hoàn tất toàn bộ quy trình |

Ví dụ, Order Service đổi response từ:

~~~json
{
  "orderId": "O-1042",
  "status": "PLACED",
  "total": 250000
}
~~~

thành:

~~~json
{
  "orderId": "O-1042",
  "state": "PLACED",
  "total": 250000
}
~~~

Code provider có thể biên dịch và đóng gói hoàn toàn bình thường. Unit test của provider cũng có thể pass nếu test đã được cập nhật theo trường mới. Nhưng Reporting Service vẫn đọc trường status nên bị lỗi khi chạy. Đây là lỗi hợp đồng mà build của provider không thể tự phát hiện nếu không kiểm tra kỳ vọng consumer.

Chiều ngược lại cũng có thể xảy ra: contract artifact mô tả đúng response nhưng build provider thất bại vì một class không biên dịch. Contract chỉ có ý nghĩa khi implementation có thể được tạo và kiểm tra.

## 2. Build check xác nhận điều gì?

Build là quá trình biến mã nguồn và tài nguyên thành artifact có thể sử dụng. Tùy hệ sinh thái, nó có thể gồm nhiều bước:

1. Resolve dependency và plugin.
2. Sinh mã nguồn nếu dự án có code generation.
3. Compile production code.
4. Compile test code.
5. Chạy static analysis hoặc lint.
6. Chạy unit test theo cấu hình build.
7. Đóng gói JAR, WAR, image hoặc artifact tương ứng.
8. Kiểm tra artifact và metadata được tạo.

Ví dụ với Java:

~~~bash
./mvnw clean verify
~~~

hoặc:

~~~bash
./gradlew clean build
~~~

Lệnh cụ thể phụ thuộc cấu hình repository. Không nên giả định một lệnh build luôn bao gồm mọi kiểm tra: có dự án tách integration test, architecture test hoặc contract verification thành task riêng.

Build check có thể phát hiện:

- Lỗi cú pháp, kiểu và tham chiếu.
- Dependency hoặc plugin không resolve được.
- Annotation processor hoặc code generator thất bại.
- Test code không biên dịch.
- Lỗi unit test được gắn vào lifecycle build.
- Tài nguyên hoặc cấu hình không được đóng gói.
- Quy tắc lint/static analysis bị vi phạm nếu được cấu hình làm quality gate.

Build thành công chỉ cho thấy các bước được cấu hình đã thành công. Nó không chứng minh consumer hiện tại có thể hiểu response, xử lý event hoặc dựa vào ngữ nghĩa của provider.

## 3. Đánh giá hợp đồng hành vi xác nhận điều gì?

Hợp đồng hành vi mô tả điều consumer có thể quan sát và dựa vào khi cộng tác với provider. Hợp đồng có thể là HTTP API, event schema, message, file format, command-line interface hoặc port nội bộ giữa các module.

Ví dụ với API, contract có thể bảo vệ:

- Method, path và header cần thiết.
- Request fields, kiểu dữ liệu và quy tắc bắt buộc.
- Response status và cấu trúc dữ liệu.
- Ý nghĩa của từng trường, đơn vị và giá trị được phép.
- Hành vi với dữ liệu không tồn tại hoặc không hợp lệ.
- Quy tắc xác thực, phân quyền và lỗi.
- Tính tương thích giữa các phiên bản cùng tồn tại.

Với event, contract còn cần xác định event type, schema version, metadata, partition key, thứ tự và delivery semantics phù hợp.

Điều quan trọng là đánh giá **hành vi quan sát được**, không kiểm tra chi tiết implementation không thuộc hợp đồng. Consumer quan tâm rằng OrderPlaced mang đúng order ID, tổng tiền và thời điểm nghiệp vụ; nó không cần biết provider lưu dữ liệu bằng JPA hay JDBC.

## 4. Vì sao cần kết hợp cả hai lớp?

Có bốn tình huống cơ bản:

| Build check | Contract check | Ý nghĩa | Quyết định |
|---|---|---|---|
| Pass | Pass | Artifact hợp lệ và các hợp đồng đã kiểm tra vẫn tương thích | Có thể tiếp tục các gate còn lại |
| Pass | Fail | Mã build được nhưng có thay đổi không đáp ứng consumer | Chặn phát hành hoặc yêu cầu kế hoạch migration |
| Fail | Pass hoặc chưa chạy | Hợp đồng mô tả đúng nhưng implementation không build được | Chặn; sửa lỗi build trước |
| Fail | Fail | Có cả lỗi artifact và lỗi hợp đồng | Phân loại, sửa theo phụ thuộc và chạy lại |

Contract pass không thay thế build pass. Contract có thể được tạo từ một mock hoặc artifact schema độc lập, trong khi implementation mới không biên dịch.

Build pass cũng không thay thế contract pass. Compiler không biết một consumer đang phụ thuộc vào field nào hoặc một giá trị trạng thái có ý nghĩa nghiệp vụ gì, trừ khi các quy tắc đó được mã hóa thành kiểm tra riêng.

Khi kết hợp, nhóm có bằng chứng ở cả hai phía: thành phần có thể được tạo ra và vẫn đáp ứng cam kết với consumer.

## 5. Xác định phạm vi contract trước khi thêm quality gate

Không phải mọi hàm hoặc class đều cần contract test liên dịch vụ. Hãy bắt đầu từ những ranh giới có consumer độc lập hoặc có nguy cơ thay đổi gây tác động dây chuyền:

- REST hoặc GraphQL API được dịch vụ khác sử dụng.
- Event hoặc message được consumer xử lý bất đồng bộ.
- File import/export có schema được hệ thống khác đọc.
- Port giữa module có vòng đời hoặc quyền sở hữu khác nhau.
- SDK hoặc thư viện công khai cho consumer ngoài repository.
- Hợp đồng plugin hoặc extension point.

Với hàm nội bộ trong cùng module, unit test và architecture test có thể phù hợp hơn. Nếu mọi class đều được biến thành contract riêng, chi phí quản lý contract sẽ lớn hơn giá trị bảo vệ.

Mỗi contract nên có owner, consumer, mục đích sử dụng, phiên bản và phạm vi hỗ trợ. Nếu không xác định được ai dựa vào hợp đồng, rất khó quyết định thay đổi nào là breaking hoặc khi nào có thể gỡ hợp đồng cũ.

## 6. Kết hợp compile và architecture check

Build check có thể làm nhiều hơn việc compile. Một dự án liên kết lỏng có thể cấu hình các quy tắc kiến trúc để ngăn dependency đi sai chiều.

Ví dụ, domain và application không được import Spring hoặc adapter:

~~~java
@AnalyzeClasses(packages = "com.example.orders")
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnSpring =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("org.springframework..");

    @ArchTest
    static final ArchRule domainMustNotDependOnAdapters =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter..");
}
~~~

Đây là ví dụ theo phong cách ArchUnit; package và cú pháp cần điều chỉnh theo dự án. Quy tắc có thể chạy như test trong build.

Architecture test bảo vệ hướng phụ thuộc và ranh giới module. Nó không thay contract test: một module có thể tuân thủ dependency direction nhưng vẫn trả sai status hoặc đổi ngữ nghĩa event.

Hãy chọn quy tắc có ý nghĩa với kiến trúc thực tế. Tránh tạo danh sách cấm quá rộng khiến code hợp lệ khó phát triển hoặc test chỉ kiểm tra tên package mà không bảo vệ ranh giới thực.

## 7. Consumer contract và provider verification

Một cách kết hợp phổ biến là consumer-driven contract testing:

1. Consumer kiểm thử cách nó gọi provider và tạo contract artifact.
2. Contract artifact được lưu và version hóa.
3. Provider build implementation.
4. Provider verification chạy contract trên ứng dụng hoặc adapter của provider.
5. CI tổng hợp kết quả theo provider version và consumer version.
6. Deployment gate kiểm tra các tổ hợp phiên bản cần cùng tồn tại.

~~~mermaid
flowchart TD
    C[Consumer source change] --> CB[Consumer build]
    CB --> CT[Consumer contract test]
    CT --> CA[Publish contract artifact]
    P[Provider source change] --> PB[Provider build and unit tests]
    PB --> PV[Provider verification]
    CA --> PV
    PV --> M{All supported contracts pass?}
    M -->|Yes| A[Artifact eligible for release]
    M -->|No| X[Block and investigate]
~~~

Consumer test nên phản ánh request/response hoặc event mà consumer thực sự sử dụng. Provider verification cần thực thi đủ đường đi của provider để kiểm tra hợp đồng công khai, nhưng không nhất thiết khởi động toàn bộ hệ thống production.

Không nên chỉ kiểm tra consumer bằng mock tự viết rồi kết luận provider tương thích. Mock có thể tiếp tục trả field cũ ngay cả khi provider đã xóa field đó. Contract artifact chung và provider verification kết nối kỳ vọng của hai bên.

## 8. Ví dụ: build pass nhưng hành vi không tương thích

Giả sử Order Service có response model:

~~~java
public record OrderResponse(
    String orderId,
    String status,
    long total
) {}
~~~

Consumer Reporting đọc status để quyết định đơn nào được đưa vào báo cáo. Provider đổi model:

~~~java
public record OrderResponse(
    String orderId,
    String state,
    long total
) {}
~~~

Các class provider vẫn compile. Unit test provider được cập nhật theo model mới và pass. Artifact được đóng gói thành công.

Nhưng contract của Reporting vẫn yêu cầu status. Provider verification với contract đang hoạt động sẽ thất bại vì response không còn field đó. Pipeline nên chặn release hoặc yêu cầu thay đổi tương thích.

Một cách chuyển đổi an toàn hơn:

1. Provider thêm state nhưng tiếp tục trả status theo cùng ngữ nghĩa.
2. Build và contract verification xác nhận cả consumer cũ lẫn mới được phục vụ.
3. Consumer chuyển sang đọc state.
4. Telemetry xác nhận không còn consumer được hỗ trợ dùng status.
5. Provider deprecate và loại bỏ status trong thay đổi riêng.

Cách này cho phép hai bên deploy ở thời điểm khác nhau mà vẫn giữ hợp đồng trong giai đoạn chuyển đổi.

## 9. Ví dụ: build pass nhưng event contract sai ngữ nghĩa

Một event có thể giữ nguyên cấu trúc JSON nhưng đổi ý nghĩa trường:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "total": 250000,
  "currency": "VND"
}
~~~

Trước đây total là số tiền sau giảm giá; sau thay đổi, producer dùng nó để biểu diễn số tiền trước giảm giá. Schema vẫn hợp lệ, serializer vẫn chạy và build vẫn pass. Consumer Analytics có thể tính doanh thu cao hơn thực tế.

Contract cần bảo vệ ngữ nghĩa, không chỉ kiểu dữ liệu. Nếu ý nghĩa thay đổi, cần trường hoặc event version mới, tài liệu rõ và kế hoạch chuyển consumer. Một schema compatibility checker không tự phát hiện được mọi thay đổi ngữ nghĩa nếu schema không thay đổi.

## 10. Thiết kế pipeline CI theo lớp và theo chi phí

Một pipeline có thể chia thành các giai đoạn:

~~~mermaid
flowchart TD
    A[Commit or pull request] --> B[Compile and dependency resolution]
    B --> C[Static analysis and architecture rules]
    C --> D[Unit tests]
    D --> E[Package artifact]
    E --> F[Consumer contract generation or retrieval]
    F --> G[Provider contract verification]
    G --> H[Integration tests]
    H --> I[Compatibility and release gates]
    I --> J[Build artifact ready for deployment]
~~~

Không phải mọi stage đều phải chạy tuần tự trong một job. Các job độc lập có thể chạy song song, miễn là provider verification dùng đúng artifact và contract version.

Một cách phân tầng hợp lý:

- **Mỗi commit:** compile, static checks, architecture rules và unit tests nhanh.
- **Pull request:** build artifact, consumer contract test hoặc provider verification liên quan.
- **Trước merge hoặc release:** kiểm tra tất cả contract còn được hỗ trợ và ma trận phiên bản.
- **Trước production:** integration test cần hạ tầng thật, kiểm tra cấu hình và deployment readiness.
- **Sau deploy:** smoke test và quan sát metric để xác nhận môi trường thực tế.

Hãy ưu tiên feedback nhanh cho lỗi rẻ để phát hiện. Các kiểm tra cần container hoặc nhiều dịch vụ có thể chạy ở stage sau, nhưng phải chạy trước khi thay đổi được phát hành nếu chúng bảo vệ hợp đồng quan trọng.

## 11. Quality gate nên dựa trên rủi ro và ownership

Một quality gate tốt cần trả lời rõ vì sao build hoặc release bị chặn. Không nên có một trạng thái chung chung pipeline đỏ mà không cho biết lỗi thuộc compile, architecture, unit hay contract.

| Thay đổi | Build check | Contract check | Gate |
|---|---|---|---|
| Sửa thuật toán nội bộ, không đổi API | Compile, unit, architecture | Contract liên quan có thể không cần chạy lại nếu pipeline xác định được phạm vi | Theo test nội bộ |
| Thêm field response tùy chọn | Build đầy đủ | Consumer cũ và mới | Chỉ release khi tương thích |
| Xóa field đang dùng | Build đầy đủ | Contract consumer đang hoạt động | Chặn đến khi migration xong |
| Đổi ý nghĩa event field | Build, schema validation | Contract ngữ nghĩa và consumer | Xem như breaking change |
| Nâng cấp framework | Compile, static, integration | Contract công khai vẫn phải pass | Không cho framework upgrade làm lệch API |
| Đổi persistence implementation | Build, adapter integration | Contract công khai của provider | Consumer không cần biết implementation đổi |

Quyền sở hữu cũng cần rõ:

- Consumer owner chịu trách nhiệm khai báo kỳ vọng thực tế.
- Provider owner chịu trách nhiệm duy trì và xác minh hợp đồng công bố.
- Platform/CI owner chịu trách nhiệm lưu artifact, truy vấn phiên bản và thực thi gate.
- Nhóm kiến trúc hoặc module owner chịu trách nhiệm quy tắc dependency direction khi có quy ước chung.

Nếu contract fail, cần hiển thị consumer nào bị ảnh hưởng, tương tác nào thất bại và phiên bản provider nào đang được kiểm tra. Điều này giúp sửa đúng ranh giới thay vì cập nhật hàng loạt test để pipeline xanh trở lại.

## 12. Quản lý contract artifact và ma trận phiên bản

Contract artifact cần được lưu cùng thông tin nguồn gốc:

- Tên consumer và provider.
- Phiên bản consumer tạo contract.
- Phiên bản contract/schema.
- Commit hoặc build tạo artifact.
- Trạng thái còn hoạt động, deprecated hay retired.
- Owner và thời hạn hỗ trợ nếu có.

Trong rolling deployment, provider v2 có thể phải phục vụ consumer v1 và v2 cùng lúc. Vì vậy, kiểm tra chỉ cặp mới nhất không đủ.

| Provider | Consumer | Kết quả cần xác minh |
|---|---|---|
| v1 | v1 | Hợp đồng hiện tại |
| v2 | v1 | Tương thích trong giai đoạn rollout |
| v2 | v2 | Hợp đồng mới |
| v3 | v1 | Chỉ hỗ trợ nếu còn trong chính sách tương thích |
| v3 | v2 | Tương thích nếu consumer này còn hoạt động |

Ma trận không cần chứa mọi tổ hợp lịch sử. Nó phải phản ánh các phiên bản có thể thực sự cùng tồn tại trong production và những phiên bản được cam kết hỗ trợ.

Khi consumer ngừng hoạt động, contract cần được retire có kiểm soát. Nếu không, provider sẽ bị giữ lại các trường hoặc endpoint cũ vô thời hạn.

## 13. Phân biệt contract schema với contract hành vi

Schema validation xác nhận cấu trúc: field có tồn tại, kiểu dữ liệu đúng, enum và constraint phù hợp. Contract hành vi còn bao gồm ngữ nghĩa và phản ứng của hệ thống.

Ví dụ:

- total là số không nói rõ đó là tổng trước hay sau thuế.
- occurredAt là chuỗi không nói rõ timezone.
- status là enum không bảo đảm consumer hiểu đúng chuyển trạng thái.
- HTTP 200 không bảo đảm thao tác đã được commit.
- Event có schema hợp lệ không bảo đảm nó được phát sau khi transaction thành công.

Vì vậy, cần kết hợp:

- Schema compatibility check cho cấu trúc.
- Consumer/provider contract test cho tương tác.
- Unit test cho quy tắc và mapping ngữ nghĩa.
- Integration test cho transaction, serialization và adapter.
- End-to-end test cho những luồng nghiệp vụ quan trọng.

Không nên yêu cầu một công cụ duy nhất chứng minh mọi thuộc tính của hợp đồng.

## 14. Xử lý contract fail một cách có kiểm soát

Khi contract verification thất bại, không nên tự động sửa contract để khớp provider mới. Trước hết cần xác định lỗi là:

1. Provider vô tình phá vỡ cam kết hiện tại.
2. Consumer contract chứa giả định không còn được sử dụng.
3. Hai bên đã thống nhất thay đổi nhưng chưa cập nhật version hoặc kế hoạch rollout.
4. Provider state hoặc test fixture sai.
5. Contract test quá chặt và đang kiểm tra chi tiết không thuộc hợp đồng.
6. Lỗi môi trường test khiến provider verification không tái lập.

Quy trình xử lý:

- Đọc interaction và trường thất bại.
- Xác định consumer owner và provider owner.
- So sánh thay đổi với hợp đồng được công bố.
- Phân loại breaking hay non-breaking theo cả cấu trúc và ngữ nghĩa.
- Nếu provider sai, khôi phục tương thích.
- Nếu hợp đồng thay đổi có chủ đích, version hóa và lập kế hoạch migration.
- Nếu test sai phạm vi, sửa test cùng lý do và bằng chứng.
- Chạy lại build và contract gate trên artifact cuối cùng.

Không bỏ qua gate bằng cách tắt test mà không có ngoại lệ được quản lý. Nếu cần hotfix khẩn cấp, ngoại lệ phải có owner, phạm vi consumer, thời hạn và kế hoạch xác minh sau đó.

## 15. Tránh pipeline chậm và kiểm thử trùng lặp

Kết hợp build và contract không có nghĩa mọi test phải chạy nhiều lần ở mọi stage. Cần phân loại test theo tốc độ, phạm vi và rủi ro.

Một số nguyên tắc:

- Compile một lần cho mỗi artifact và tái sử dụng artifact đã tạo.
- Chạy unit test gần với module thay đổi.
- Chạy architecture rules khi code hoặc dependency graph có thay đổi liên quan.
- Tạo contract từ consumer test và lưu artifact, tránh tái tạo không cần thiết.
- Chạy provider verification với tập contract đang hoạt động.
- Dùng integration test cho hạ tầng mà contract test không bao phủ.
- Dùng end-to-end test có chọn lọc cho hành trình rủi ro cao.
- Phân nhóm test theo owner và báo cáo kết quả theo từng ranh giới.

Không nên bỏ contract test chỉ vì pipeline chậm. Hãy đo thời gian, loại bỏ contract trùng, tối ưu provider state và chạy song song những tương tác độc lập. Nếu có thể xác định chính xác consumer bị ảnh hưởng, CI có thể chạy tập contract liên quan trước rồi chạy toàn bộ tập ở release gate.

## 16. Ví dụ pipeline ở mức khái niệm

Một cấu hình CI có thể thể hiện rõ hai nhóm gate:

~~~yaml
stages:
  - build
  - verify-internal
  - verify-contract
  - release-check

build:
  stage: build
  script:
    - ./mvnw -B clean package

internal_checks:
  stage: verify-internal
  script:
    - ./mvnw -B test
    - ./mvnw -B verify -DskipPackage

contract_checks:
  stage: verify-contract
  script:
    - ./mvnw -B pact:verify
  needs:
    - build
    - internal_checks

release_compatibility:
  stage: release-check
  script:
    - ./scripts/check-supported-contract-matrix
  needs:
    - contract_checks
~~~

Đây là cấu hình minh họa, không phải file có thể chạy nguyên trạng. Tên task và cách tái sử dụng artifact phụ thuộc build tool, plugin contract và nền tảng CI. Trong dự án thật, tránh build lại khác cấu hình giữa build stage và verification stage; provider verification nên chạy trên đúng artifact hoặc source revision dự kiến phát hành.

## 17. Đo lường hiệu quả của hai lớp kiểm tra

Không chỉ đếm số test pass. Hãy theo dõi liệu các gate có phát hiện đúng rủi ro và giúp giảm tác động dây chuyền không.

Một số chỉ số hữu ích:

- Tỷ lệ breaking change được phát hiện trước merge hoặc deploy.
- Số lỗi contract xuất hiện sau production release.
- Thời gian từ lúc contract fail đến khi xác định owner và nguyên nhân.
- Số consumer bị ảnh hưởng bởi một thay đổi provider.
- Tỷ lệ build pass nhưng contract fail.
- Thời gian pipeline và thời gian chờ provider verification.
- Số contract cũ còn phải duy trì.
- Tỷ lệ release cần phối hợp nhiều dịch vụ.

Chỉ số cần được diễn giải theo bối cảnh. Tỷ lệ contract fail cao có thể cho thấy provider thường xuyên phá hợp đồng, hoặc contract đang kiểm tra quá chặt. Tỷ lệ fail thấp có thể là tín hiệu tốt, nhưng cũng có thể do consumer chưa khai báo đủ kỳ vọng.

Hãy xem cả false positive, lỗi lọt production và mức độ sử dụng thực tế của contract.

## 18. Những sai lầm thường gặp

**Coi build pass là bằng chứng tương thích.** Compiler không biết consumer đang dựa vào field hoặc ngữ nghĩa nào. Chạy contract verification cho ranh giới có consumer.

**Coi contract pass là bằng chứng artifact hợp lệ.** Contract có thể được kiểm tra trên mock hoặc schema độc lập. Build và package vẫn phải pass.

**Chỉ kiểm tra cấu trúc JSON.** Schema đúng nhưng ý nghĩa trường, status hoặc thời điểm phát event có thể sai. Bảo vệ ngữ nghĩa consumer dựa vào.

**Chỉ kiểm tra consumer mới nhất.** Phiên bản cũ có thể vẫn chạy trong rollout. Kiểm tra các tổ hợp còn được hỗ trợ.

**Đưa mọi chi tiết nội bộ vào contract.** Contract quá chặt ngăn provider refactor. Chỉ kiểm tra điều consumer thực sự quan sát.

**Cập nhật contract ngay khi provider thay đổi.** Điều đó có thể che giấu breaking change. Xác định thay đổi có được thống nhất và có kế hoạch migration hay không.

**Chạy toàn bộ end-to-end test để thay contract test.** E2E test có chi phí cao và khó xác định ranh giới gây lỗi. Dùng contract test cho tương thích, E2E cho hành trình quan trọng.

**Tắt gate khi pipeline đỏ mà không phân loại.** Lỗi có thể là regression thật. Xác định nguyên nhân và quản lý ngoại lệ có thời hạn.

**Không retire contract cũ.** Provider phải duy trì tương thích mãi mãi. Dùng telemetry và chính sách deprecation rõ ràng.

## 19. Quy trình review thay đổi trước khi merge

Với một thay đổi có thể ảnh hưởng ranh giới module hoặc dịch vụ, hãy kiểm tra theo thứ tự:

1. **Xác định phạm vi:** thay đổi code, dependency, API, event, schema hay cấu hình?
2. **Chạy build:** compile, package và các kiểm tra nội bộ đã cấu hình.
3. **Kiểm tra kiến trúc:** dependency direction và ranh giới module còn đúng không?
4. **Chạy unit test:** logic thay đổi có giữ quy tắc nghiệp vụ không?
5. **Xác định consumer:** những thành phần nào đang sử dụng hợp đồng?
6. **Đánh giá contract:** request, response, lỗi, schema và ngữ nghĩa có thay đổi không?
7. **Chạy consumer/provider verification:** các contract đang hoạt động có pass không?
8. **Kiểm tra phiên bản:** consumer cũ và mới có thể cùng tồn tại trong rollout không?
9. **Chạy integration test phù hợp:** adapter và hạ tầng có hoạt động như dự kiến không?
10. **Quyết định release:** cho phép phát hành, yêu cầu expand-contract hoặc lập kế hoạch breaking change.

Checklist ngắn cho reviewer:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Artifact có build được không? | Build log và artifact thành công |
| Dependency direction có đúng không? | Architecture/static checks |
| Logic nội bộ có được bảo vệ không? | Unit test liên quan |
| Consumer có tiếp tục hoạt động không? | Contract verification |
| Ngữ nghĩa dữ liệu có giữ nguyên không? | Contract assertion và test nghiệp vụ |
| Phiên bản cũ có coexist được không? | Compatibility matrix |
| Adapter/hạ tầng có đúng không? | Integration test cần thiết |
| Có kế hoạch deprecation nếu breaking không? | Owner, telemetry và thời hạn |

## Kết luận

Build check xác nhận mã nguồn và artifact có thể được tạo theo các bước đã cấu hình; contract evaluation xác nhận provider vẫn đáp ứng những gì consumer quan sát và dựa vào. Hai lớp kiểm tra cần đi cùng nhau vì build thành công không chứng minh tương thích hành vi, còn contract pass không chứng minh implementation có thể build và chạy. Kết hợp compile, static và architecture checks, unit test, consumer/provider contract verification cùng integration test theo rủi ro tạo thành quality gate rõ ràng. Khi contract được quản lý theo owner và phiên bản, nhóm có thể phát hiện breaking change sớm, bảo vệ ranh giới cộng tác và giảm nhu cầu triển khai nhiều thành phần cùng lúc.
