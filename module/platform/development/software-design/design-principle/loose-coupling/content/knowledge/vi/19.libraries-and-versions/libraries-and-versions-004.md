# Kiểm soát phụ thuộc bắc cầu và xung đột phiên bản

Một ứng dụng hiếm khi chỉ phụ thuộc vào những thư viện được khai báo trực tiếp. Mỗi thư viện có thể kéo theo nhiều thư viện khác để xử lý serialization, logging, HTTP, parsing hoặc các tiện ích nền tảng. Những thư viện được kéo vào theo cách đó là **phụ thuộc bắc cầu** (transitive dependencies).

Khi nhiều nhánh trong đồ thị phụ thuộc yêu cầu các phiên bản khác nhau của cùng một thư viện, công cụ build phải giải quyết xung đột. Nếu lựa chọn phiên bản không tương thích với một nhánh, ứng dụng có thể build thành công nhưng lỗi lúc chạy, hoặc một thay đổi nhỏ trong thư viện trực tiếp làm thay đổi cả cây phụ thuộc.

Trong thiết kế liên kết lỏng, cần kiểm soát cả hợp đồng của thư viện trực tiếp lẫn những chi tiết hạ tầng nằm phía sau nó. Mục tiêu không phải loại bỏ mọi phụ thuộc bắc cầu, mà là biết chúng đến từ đâu, phiên bản nào thực sự được chọn, phạm vi ảnh hưởng ra sao và cách thay đổi mà không làm lan truyền ràng buộc vào logic nghiệp vụ.

## 1. Hiểu đồ thị phụ thuộc

### 1.1. Phụ thuộc trực tiếp và phụ thuộc bắc cầu

Phụ thuộc trực tiếp là thư viện mà mã nguồn của module khai báo và sử dụng trực tiếp. Phụ thuộc bắc cầu là thư viện được một dependency khác khai báo và được công cụ quản lý phụ thuộc đưa vào đồ thị.

Ví dụ:

~~~text
Ứng dụng
├── payment-client 4.x
│   ├── http-core 2.x
│   └── json-codec 3.x
└── reporting-sdk 7.x
    ├── http-core 1.x
    └── csv-parser 5.x
~~~

Ứng dụng khai báo payment-client và reporting-sdk. Nó không trực tiếp khai báo http-core trong ví dụ này, nhưng cả hai nhánh đều yêu cầu thư viện đó với các dải phiên bản khác nhau.

Đồ thị có thể biểu diễn:

~~~mermaid
flowchart TD
    APP[Application] --> PAY[payment-client 4.x]
    APP --> REPORT[reporting-sdk 7.x]
    PAY --> HTTP2[http-core 2.x]
    REPORT --> HTTP1[http-core 1.x]
    PAY --> JSON[json-codec 3.x]
    REPORT --> CSV[csv-parser 5.x]
~~~

Đồ thị phụ thuộc là đầu vào để resolver chọn phiên bản, không phải cam kết rằng mọi phiên bản được yêu cầu sẽ cùng xuất hiện trong runtime.

### 1.2. Vì sao phụ thuộc bắc cầu vẫn ảnh hưởng ứng dụng?

Một thư viện bắc cầu có thể:

- Được nạp vào classpath hoặc runtime bundle.
- Cung cấp kiểu dữ liệu mà API của thư viện trực tiếp làm lộ ra.
- Đăng ký plugin, serializer, logging provider hoặc service provider.
- Tạo kết nối mạng, đọc cấu hình hoặc khởi tạo tài nguyên.
- Mang theo lỗ hổng bảo mật hoặc giấy phép cần tuân thủ.
- Thay đổi hành vi khi resolver chọn phiên bản khác.

Vì vậy, dù mã nguồn ứng dụng không import trực tiếp thư viện đó, thay đổi ở nó vẫn có thể ảnh hưởng build, startup, runtime, hiệu năng hoặc bảo mật.

### 1.3. Đọc đồ thị theo đường dẫn nguồn gốc

Khi phát hiện một dependency đáng chú ý, cần tìm đường dẫn từ module của mình đến dependency đó. Chỉ biết tên và phiên bản cuối cùng là chưa đủ.

Ví dụ, nếu http-core xuất hiện hai lần, cần biết:

- Nhánh nào yêu cầu phiên bản 1.x?
- Nhánh nào yêu cầu phiên bản 2.x?
- Phiên bản được chọn bởi quy tắc nào?
- Có bản sao nào bị loại bỏ hoặc bị thay thế?
- Dependency đó được dùng ở compile, test hay runtime?
- Có nhiều bản sao thực sự được đóng gói hay resolver chỉ chọn một?

Đường dẫn nguồn gốc giúp quyết định nên nâng thư viện cha, điều chỉnh constraint, loại bỏ nhánh không cần thiết hay cô lập implementation.

## 2. Xung đột phiên bản là gì?

### 2.1. Nhiều dependency yêu cầu các phiên bản khác nhau

Giả sử ứng dụng dùng hai thư viện:

- payment-client yêu cầu http-core trong dải 2.x.
- reporting-sdk yêu cầu http-core trong dải 1.x.

Tùy hệ sinh thái và cấu hình resolver, hệ thống có thể chọn một phiên bản dùng chung, cài nhiều phiên bản song song, hoặc từ chối giải dependency nếu các constraint không thể thỏa mãn.

Không có một quy tắc resolution chung cho mọi package manager. Phải đọc kết quả của công cụ đang dùng thay vì đoán phiên bản cuối cùng từ file manifest.

### 2.2. Xung đột không chỉ là hai số phiên bản khác nhau

Các dạng vấn đề thường gặp:

| Dạng vấn đề | Biểu hiện | Rủi ro |
|---|---|---|
| Constraint không giao nhau | Một thư viện yêu cầu 1.x, thư viện khác chỉ chấp nhận 3.x | Resolver không tìm được tập phiên bản hợp lệ |
| Version mediation | Nhiều nhánh yêu cầu các phiên bản khác nhau | Phiên bản được chọn có thể không tương thích với một nhánh |
| Duplicate packages | Nhiều bản của cùng package được cài | Kích thước tăng, kiểu hoặc class có thể không tương thích |
| Binary incompatibility | API hoặc ABI đã thay đổi | Lỗi linkage hoặc lỗi runtime |
| Behavioral incompatibility | Cùng API nhưng hành vi hoặc mặc định thay đổi | Lỗi logic khó phát hiện |
| Classpath conflict | Nhiều JAR chứa cùng class hoặc service provider | Class bị nạp sai hoặc hành vi khó dự đoán |
| Native dependency conflict | Hai thư viện yêu cầu phiên bản native runtime khác nhau | Lỗi nạp thư viện hoặc crash |
| Security conflict | Dependency bắc cầu có lỗ hổng đã biết | Tăng rủi ro khai thác và nghĩa vụ nâng cấp |

Một resolver có thể tìm được tập dependency hợp lệ theo metadata, nhưng điều đó không chứng minh ứng dụng tương thích về hành vi. Build thành công chỉ là một phần của xác minh.

### 2.3. Phân biệt lỗi resolution và lỗi tương thích

- **Resolution failure:** package manager không tìm được tập phiên bản thỏa constraint.
- **Compile failure:** API hoặc kiểu dữ liệu không còn phù hợp với mã nguồn.
- **Linkage/runtime failure:** chương trình tham chiếu symbol, method hoặc class không có trong phiên bản được nạp.
- **Behavioral failure:** chương trình chạy nhưng kết quả thay đổi ngoài dự kiến.
- **Operational failure:** thư viện mới thay đổi timeout, retry, pool, logging hoặc tài nguyên khiến hệ thống hoạt động khác.

Cách điều tra và kiểm thử cần bao phủ cả các lớp này.

## 3. Hiểu quy tắc phiên bản và SemVer

### 3.1. Semantic Versioning

Với thư viện tuân theo Semantic Versioning, phiên bản thường có dạng:

~~~text
MAJOR.MINOR.PATCH
~~~

- **MAJOR:** thay đổi không tương thích theo cam kết API của nhà phát hành.
- **MINOR:** bổ sung chức năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược.

Ví dụ, nâng từ 2.4.1 lên 2.4.3 thường được kỳ vọng là bản vá tương thích; nâng lên 2.5.0 thường bổ sung tính năng; nâng lên 3.0.0 có thể có thay đổi không tương thích.

Đây là cam kết của nhà phát hành, không phải bằng chứng tự động rằng mọi consumer đều tương thích. Một thư viện có thể không tuân thủ SemVer, có thể thay đổi hành vi ngoài dự kiến hoặc có thể công bố sai metadata.

### 3.2. Version range không phải phiên bản đã cài

Manifest có thể khai báo một dải phiên bản thay vì một phiên bản cố định. Ví dụ minh họa với npm:

~~~json
{
  "dependencies": {
    "http-client": "^4.2.0",
    "schema-tools": "~2.5.1"
  }
}
~~~

Với quy tắc range của npm:

- Dấu caret thường cho phép cập nhật tương thích theo SemVer trong cùng major, với quy tắc riêng cho phiên bản 0.x.
- Dấu tilde thường giới hạn cập nhật ở phạm vi patch trong minor đã khai báo.
- Một range không chỉ ra chính xác phiên bản cuối cùng được cài.

Lockfile ghi lại kết quả giải dependency cụ thể cho một lần cài đặt. Vì vậy, cần xem cả manifest và lockfile khi điều tra.

### 3.3. Phiên bản prerelease và major 0 cần thận trọng

Các phiên bản prerelease như alpha, beta hoặc rc có thể thay đổi trước khi phát hành ổn định. Nhiều resolver không tự chọn prerelease khi range không cho phép rõ ràng.

Với phiên bản 0.x, phạm vi tương thích thường được hiểu thận trọng hơn vì API có thể chưa ổn định. Không giả định nâng patch/minor của một package 0.x luôn an toàn như thư viện đã cam kết SemVer ổn định.

### 3.4. Constraint là một phần của hợp đồng

Khai báo version range thể hiện mức thay đổi mà module sẵn sàng chấp nhận. Nếu một thư viện chỉ được kiểm thử với một major cụ thể, constraint nên phản ánh điều đó.

Tránh khai báo range quá rộng chỉ để resolver luôn tìm được một phiên bản. Cũng tránh pin mọi dependency vào một patch cố định mà không có quy trình cập nhật bảo mật và tương thích.

Chọn constraint theo:

- Cam kết tương thích của nhà phát hành.
- API thực sự được sử dụng.
- Mức độ rủi ro khi thay đổi.
- Khả năng kiểm thử tự động.
- Chính sách cập nhật và phát hành của dự án.

## 4. Khai báo trực tiếp những gì mã nguồn sử dụng

### 4.1. Không dựa vào dependency bắc cầu một cách tình cờ

Giả sử mã nguồn ứng dụng import trực tiếp json-codec, nhưng package.json chỉ khai báo payment-client. Hiện tại payment-client cũng phụ thuộc json-codec nên dự án build được.

~~~ts
import { parseJson } from "json-codec";

export function parsePaymentResponse(payload: string) {
  return parseJson(payload);
}
~~~

Ứng dụng đang dùng một package mà nó không khai báo trực tiếp. Nếu payment-client bỏ json-codec hoặc đổi phiên bản, ứng dụng có thể không còn resolve được package này.

Nếu mã nguồn thực sự dùng thư viện đó, hãy khai báo nó như dependency trực tiếp và quản lý phiên bản theo chính sách của dự án.

### 4.2. Dependency graph không thay thế ownership

Mỗi module nên khai báo những thư viện mà mã nguồn hoặc API công khai của nó thực sự cần. Đừng dựa vào việc một package khác đang kéo thư viện đó vào.

Quy tắc này giúp:

- Manifest thể hiện đúng dependency của module.
- Nâng hoặc thay thư viện trực tiếp không vô tình làm hỏng client.
- Công cụ audit xác định chính xác dependency owner.
- Dự án có thể loại bỏ thư viện cha mà không làm mất dependency được dùng trực tiếp.
- Việc review thay đổi dependency dễ hiểu hơn.

### 4.3. Phân biệt dependency và peer dependency

Một số hệ sinh thái hỗ trợ peer dependency để package yêu cầu host cung cấp một thư viện tương thích, thường gặp ở plugin hoặc package tích hợp với framework.

Ví dụ, một plugin React có thể yêu cầu ứng dụng host cung cấp React ở một dải phiên bản được hỗ trợ. Khi đó, plugin không nên tự đóng gói một bản React riêng nếu điều đó phá vỡ giả định chia sẻ runtime.

Chỉ dùng peer dependency khi hợp đồng package thực sự yêu cầu host cung cấp dependency. Không chuyển một dependency bình thường thành peer chỉ để né cảnh báo xung đột.

### 4.4. Phân loại scope

Một dependency có thể chỉ cần cho compile, test, build hoặc runtime. Đặt scope chính xác giúp giảm tập thư viện được đóng gói và tránh đưa tool phát triển vào production.

Tuy nhiên, đừng đánh dấu runtime dependency thành test-only chỉ để làm gọn package. Hãy xác định dependency có cần khi ứng dụng chạy thực tế hay không.

## 5. Khóa và tái lập kết quả giải dependency

### 5.1. Lockfile ghi lại dependency graph cụ thể

Các hệ sinh thái phổ biến dùng lockfile hoặc cơ chế tương đương:

| Hệ sinh thái | Manifest | Lock hoặc cơ chế khóa thường gặp |
|---|---|---|
| Node.js / npm | package.json | package-lock.json |
| pnpm | package.json | pnpm-lock.yaml |
| Yarn | package.json | yarn.lock |
| Python với Poetry | pyproject.toml | poetry.lock |
| Python với uv | pyproject.toml | uv.lock |
| .NET | project/package references | packages.lock.json khi bật lock restore |
| Maven | pom.xml và dependencyManagement | thường dùng BOM, dependencyManagement và quy trình build tái lập |
| Gradle | build.gradle(.kts) | dependency locking và version catalog/platform |

Lockfile thường ghi phiên bản đã resolve, nguồn tải và thông tin integrity tùy công cụ. Nó giúp các môi trường cài cùng dependency graph trong phạm vi mà tool và cấu hình bảo đảm.

### 5.2. Ứng dụng và thư viện có nhu cầu khóa khác nhau

Ứng dụng triển khai thường cần lockfile được review và commit để build/release có thể tái lập.

Thư viện được phân phối cho người khác thường công bố dependency constraints trong manifest để consumer tự giải dependency trong môi trường của họ. Lockfile của repository thư viện có thể phục vụ test và phát triển, nhưng không phải lúc nào cũng quyết định graph của ứng dụng consumer.

Cần tuân theo quy ước của hệ sinh thái và repository. Không xóa lockfile của ứng dụng chỉ vì manifest đã có version range.

### 5.3. Cập nhật lockfile có kiểm soát

Khi nâng một dependency, lockfile có thể thay đổi nhiều package bắc cầu. Hãy xem diff để biết:

- Package nào được nâng, hạ hoặc thêm/bớt.
- Có package nào đổi major không.
- Integrity hash hoặc nguồn tải có thay đổi bất thường không.
- Dependency mới có kéo theo native binary hoặc script cài đặt không.
- Có thay đổi license hoặc security advisory cần review không.

Một lockfile diff lớn không nhất thiết sai, nhưng cần giải thích được nguyên nhân. Tránh regenerate toàn bộ lockfile bằng một tool hoặc phiên bản package manager khác mà không review tác động.

## 6. Dùng cơ chế quản lý phiên bản tập trung

### 6.1. BOM và dependency management

Trong hệ sinh thái Java/Maven, Bill of Materials (BOM) có thể quản lý tập phiên bản đã được kiểm thử cùng nhau. Module import BOM để sử dụng một bộ phiên bản thống nhất thay vì khai báo phiên bản rời rạc ở nhiều nơi.

Ví dụ minh họa:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>platform-bom</artifactId>
      <version>5.2.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

BOM giúp đồng bộ phiên bản của một họ thư viện. Nó không tự chứng minh BOM phù hợp với ứng dụng; cần chọn BOM tương thích với runtime, framework và chính sách nâng cấp.

Maven dependencyManagement quản lý phiên bản và metadata cho dependency khi được khai báo, còn dependency thực tế vẫn cần xuất hiện trong phần dependencies ở module sử dụng.

### 6.2. Version catalog và platform trong Gradle

Gradle có thể dùng version catalog để tập trung tên và phiên bản:

~~~toml
[versions]
httpCore = "4.2.1"
jsonCodec = "3.6.0"

[libraries]
http-core = { module = "org.example:http-core", version.ref = "httpCore" }
json-codec = { module = "org.example:json-codec", version.ref = "jsonCodec" }
~~~

Các module dùng alias thay vì lặp chuỗi phiên bản. Gradle platform hoặc dependency constraints có thể quản lý sự hội tụ phiên bản giữa nhiều module.

Version catalog tập trung cách khai báo; nó không thay thế kiểm tra dependency graph và không tự giải quyết mọi xung đột.

### 6.3. Central Package Management trong .NET

Với nhiều project .NET, Central Package Management có thể đặt phiên bản package ở một file chung như Directory.Packages.props. Các project khai báo package nhưng dùng phiên bản được quản lý tập trung.

Cách này giúp tránh mỗi project tự chọn một phiên bản khác nhau. Vẫn cần kiểm tra graph thực tế, target framework, transitive package và runtime behavior.

### 6.4. Một nguồn quản lý phiên bản không có nghĩa ép mọi thứ cùng phiên bản

Không nên dùng một phiên bản toàn cục cho mọi package chỉ để có vẻ thống nhất. Các package có chu kỳ phát hành và tương thích khác nhau.

Tập trung quản lý giúp review và điều phối; constraint cụ thể vẫn cần phản ánh quan hệ tương thích thật.

## 7. Chiến lược giải quyết xung đột

### 7.1. Ưu tiên nâng dependency trực tiếp gây ra nhánh cũ

Nếu một thư viện trực tiếp đang kéo phiên bản bắc cầu quá cũ, kiểm tra xem có bản nâng cấp tương thích nào của thư viện trực tiếp đã cập nhật nhánh đó chưa.

Đây thường là lựa chọn tốt vì nhà phát hành thư viện trực tiếp có thể đã kiểm thử với phiên bản mới. Nhưng vẫn cần đọc changelog và chạy test của ứng dụng.

### 7.2. Dùng constraint hoặc override khi có bằng chứng tương thích

Nếu một dependency bắc cầu cần được nâng do lỗ hổng hoặc lỗi đã biết, package manager có thể hỗ trợ override, resolution strategy hoặc dependency constraint.

Chỉ override khi:

- Đã xác định package và đường dẫn gây ra phiên bản cũ.
- Phiên bản thay thế tương thích với mọi consumer liên quan.
- Có test cho API và hành vi mà các nhánh sử dụng.
- Không vi phạm yêu cầu peer dependency hoặc runtime.
- Có ghi chú lý do và kế hoạch loại bỏ override nếu nó chỉ là biện pháp tạm thời.

Không ép phiên bản mới nhất một cách mù quáng. Một nhánh có thể đang dựa vào API đã bị loại bỏ ở phiên bản mới.

### 7.3. Exclude dependency bắc cầu khi biết chắc không cần

Có thể loại một dependency bắc cầu khỏi một nhánh nếu nó không được sử dụng hoặc được thay thế có chủ đích. Nhưng phải kiểm tra mọi đường dẫn khác.

Ví dụ minh họa Maven exclusion:

~~~xml
<dependency>
  <groupId>org.example</groupId>
  <artifactId>legacy-client</artifactId>
  <version>2.8.0</version>
  <exclusions>
    <exclusion>
      <groupId>org.example</groupId>
      <artifactId>old-json-codec</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

Exclusion chỉ loại dependency khỏi nhánh được chỉ định. Nếu một thư viện khác vẫn cần old-json-codec, package có thể vẫn xuất hiện từ nhánh khác. Nếu legacy-client thực sự cần package bị loại, runtime có thể lỗi dù build vẫn thành công.

### 7.4. Giữ nhiều phiên bản khi hệ sinh thái hỗ trợ và cần thiết

Một số package manager có thể cài nhiều phiên bản của cùng package ở các vị trí khác nhau. Một số runtime có classloader isolation hoặc assembly isolation.

Điều đó có thể hợp lệ khi hai thư viện thực sự cần các major không tương thích và có thể cô lập. Nhưng cần xem xét:

- Kích thước artifact và memory.
- Class identity hoặc type identity.
- Serialization qua ranh giới giữa hai phiên bản.
- Native library và global singleton.
- Plugin discovery và classpath shadowing.
- Lỗ hổng bảo mật tồn tại ở một bản cũ.

Không cố gộp hai phiên bản thành một nếu điều đó phá tương thích; cũng không để nhiều bản tồn tại mà không biết runtime nạp bản nào.

### 7.5. Thay thư viện cha hoặc tách adapter

Nếu một thư viện trực tiếp liên tục kéo theo cây phụ thuộc không phù hợp, có thể thay thư viện hoặc viết adapter nhỏ dựa trên giao thức ổn định.

Ví dụ, nếu application chỉ cần gửi HTTP request đơn giản, không nhất thiết phải để domain/application phụ thuộc vào toàn bộ SDK của một nhà cung cấp. Một port nhỏ và adapter có thể giới hạn phạm vi thư viện bên ngoài.

Đây là quyết định kiến trúc, không chỉ là thao tác ép version. Cần so sánh chi phí bảo trì adapter với lợi ích giảm coupling và giảm rủi ro dependency.

## 8. Công cụ kiểm tra dependency graph

### 8.1. Node.js

Một số lệnh thường dùng:

~~~bash
npm ls http-client
npm explain http-client
npm dedupe
pnpm why http-client
pnpm list --depth Infinity
yarn why http-client
~~~

- npm ls hiển thị cây package đã cài.
- npm explain giải thích vì sao package có mặt.
- pnpm why và yarn why giúp tìm dependency path.
- npm dedupe có thể sắp xếp lại cây cài đặt để dùng chung package tương thích; cần review lockfile diff sau đó.

Không chạy dedupe hoặc cập nhật lockfile trong một thay đổi mà không kiểm tra tác động đến graph.

### 8.2. Maven

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:http-core
mvn help:effective-pom
~~~

dependency:tree cho thấy đường dẫn dependency và phiên bản được resolve. effective-pom giúp kiểm tra cấu hình sau khi kế thừa parent và import BOM.

Có thể dùng Enforcer plugin với các rule phù hợp để kiểm tra dependency convergence, banned dependencies hoặc phiên bản không được phép.

### 8.3. Gradle

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency http-core --configuration runtimeClasspath
~~~

dependencies hiển thị graph theo configuration. dependencyInsight giải thích vì sao một phiên bản được chọn và những request/constraint liên quan.

Gradle có thể hiển thị version được chọn cùng lý do conflict resolution hoặc constraint. Đọc cả configuration compile và runtime nếu chúng có graph khác nhau.

### 8.4. Python

~~~bash
python -m pip show requests
python -m pip check
python -m pip freeze
~~~

pip check phát hiện các dependency đã cài nhưng có metadata yêu cầu không tương thích. pip freeze cho biết môi trường hiện tại, nhưng không thay thế file lock có nguồn gốc và hash được quản lý cho ứng dụng.

Dùng lock tool phù hợp với dự án để tái lập môi trường. Đừng coi danh sách package đã cài trên máy phát triển là nguồn chân lý duy nhất.

### 8.5. Kiểm tra runtime artifact

Dependency graph của package manager có thể khác với nội dung cuối cùng trong container, JAR, bundle hoặc image triển khai do shading, bundling, plugin hoặc bước đóng gói.

Khi lỗi chỉ xảy ra ở production:

- Kiểm tra artifact thực tế đã phát hành.
- Kiểm tra classpath hoặc module path lúc chạy.
- Kiểm tra dependency bị exclude hoặc relocate.
- Kiểm tra version trong container/base image.
- Kiểm tra native libraries và runtime extensions.

## 9. Bảo vệ ranh giới kiến trúc khỏi thư viện bên ngoài

### 9.1. Không để kiểu của thư viện bên thứ ba lan khắp application

Nếu domain model hoặc port công khai dùng trực tiếp type của SDK bên ngoài, thay SDK có thể buộc nhiều module thay đổi theo.

Ví dụ, thay vì trả về một HTTP response object của thư viện cụ thể:

~~~ts
interface CustomerDirectory {
  findCustomer(id: string): Promise<Customer | null>;
}
~~~

Adapter chuyển đổi response của SDK sang kiểu nội bộ:

~~~ts
class VendorCustomerDirectory implements CustomerDirectory {
  constructor(private readonly sdk: VendorSdk) {}

  async findCustomer(id: string): Promise<Customer | null> {
    const response = await this.sdk.customers.get(id);

    if (!response) {
      return null;
    }

    return {
      id: response.customer_id,
      displayName: response.display_name,
    };
  }
}
~~~

Khi đổi SDK hoặc phiên bản thư viện, phần thay đổi chủ yếu nằm trong adapter và test hợp đồng. Domain/application tiếp tục sử dụng Customer.

### 9.2. Hạn chế public API của module

Một module nên công bố các kiểu và thao tác mà consumer thực sự cần. Không re-export toàn bộ thư viện hạ tầng từ package public nếu không có chủ đích.

Khi kiểu của dependency bắc cầu lọt vào public API, consumer có thể phải cài đúng dependency đó hoặc bị ảnh hưởng khi module đổi phiên bản. Đây là một dạng coupling khó nhận ra qua import trong source code.

### 9.3. Chọn adapter có kích thước phù hợp

Không cần bọc mọi hàm tiện ích bên thứ ba. Hãy tạo adapter ở nơi thư viện đại diện cho một ranh giới có thể thay đổi: database, payment, messaging, cloud storage, identity hoặc protocol.

Một wrapper chuyển tiếp nguyên xi mọi method và type của SDK không tạo được abstraction hữu ích. Adapter nên dịch ngữ nghĩa bên ngoài sang hợp đồng nội bộ và giữ chi tiết vendor ở ranh giới.

## 10. Bảo mật và nguồn gốc dependency

### 10.1. Dependency bắc cầu cũng cần được audit

Một package không được khai báo trực tiếp vẫn có thể mang lỗ hổng hoặc mã cài đặt. Khi review thay đổi graph, hãy xem:

- Advisory và CVE liên quan.
- Phiên bản đã vá và phiên bản bị ảnh hưởng.
- Package có còn được duy trì không.
- Nguồn registry và integrity.
- License và nghĩa vụ phân phối.
- Script cài đặt hoặc native binary.
- Dependency có bị đổi chủ hoặc bị chiếm quyền phát hành không.

Không chỉ dựa vào số phiên bản để kết luận an toàn; đối chiếu advisory và nguồn chính thức của dự án.

### 10.2. Pinning và reproducibility không thay thế cập nhật bảo mật

Lockfile giúp tái lập graph, nhưng cũng có thể giữ một dependency dễ bị tổn thương nếu không có quy trình nâng cấp.

Nên có lịch hoặc cơ chế tự động:

- Quét dependency định kỳ.
- Phân loại mức độ nghiêm trọng.
- Tạo pull request cập nhật có diff rõ.
- Chạy test và build trên graph mới.
- Review thay đổi lớn hoặc package mới.
- Ghi nhận ngoại lệ có thời hạn nếu chưa thể nâng.

Không giữ override hoặc ngoại lệ bảo mật vô thời hạn mà không có owner.

### 10.3. Kiểm soát nguồn package

Dùng registry được tin cậy, kiểm tra package name và namespace, khóa integrity khi công cụ hỗ trợ, hạn chế dependency không cần thiết và review package mới.

Một package name gần giống package phổ biến có thể là typo-squatting. Việc thêm dependency mới cần được review cả về chức năng, nguồn gốc và quyền chạy script.

## 11. Quy trình điều tra và xử lý xung đột

Khi build hoặc runtime báo xung đột phiên bản, thực hiện theo trình tự:

1. **Tái hiện vấn đề:** ghi nhận lệnh build, target runtime, environment và lỗi chính xác.
2. **Xác định package liên quan:** lấy tên package, version được chọn và configuration bị ảnh hưởng.
3. **Dựng dependency path:** tìm mọi nhánh kéo package vào và constraint của từng nhánh.
4. **Xác định nơi sử dụng:** package nào gọi API hoặc expose type của dependency đó?
5. **Phân loại lỗi:** resolution, compile, linkage, behavior, native runtime hay security.
6. **Đánh giá giải pháp ít rủi ro:** nâng dependency cha, chỉnh constraint, dùng BOM/platform, thay adapter hoặc exclude có căn cứ.
7. **Thay đổi có phạm vi:** tránh nâng hàng loạt dependency không liên quan trong cùng một diff.
8. **Review lockfile và artifact:** xác nhận graph cuối cùng, nguồn package và version được đóng gói.
9. **Kiểm thử tương thích:** build, unit, integration, contract và smoke test ở runtime mục tiêu.
10. **Ghi nhận quyết định:** lý do chọn phiên bản, ngoại lệ, owner và thời điểm xem xét lại.

Nếu chưa biết hai phiên bản có tương thích không, giữ thay đổi ở trạng thái cần xác minh thay vì ép resolver chọn một bản rồi coi build thành công là đủ.

## 12. Kiểm thử sau khi thay đổi dependency

### 12.1. Build và kiểm tra graph

- Build tất cả module và target cần triển khai.
- Kiểm tra compile classpath và runtime classpath.
- Kiểm tra dependency convergence hoặc constraint violation nếu công cụ hỗ trợ.
- Xác nhận không có dependency trực tiếp bị dùng nhưng chưa khai báo.
- Xem artifact cuối cùng thay vì chỉ dựa vào manifest.

### 12.2. Contract test cho adapter

Nếu thư viện bên ngoài được che bởi port, contract test xác nhận adapter mới vẫn đáp ứng hợp đồng:

- Input được ánh xạ đúng.
- Output giữ nguyên ý nghĩa.
- Lỗi được phân loại đúng.
- Timeout và retry không tạo side effect trùng.
- Null, empty, enum và dữ liệu biên được xử lý như cam kết.

Có thể chạy cùng contract test trên implementation cũ và mới để so sánh hành vi.

### 12.3. Integration và runtime test

Thay đổi dependency có thể ảnh hưởng kết nối, serialization, transaction, TLS hoặc discovery. Hãy kiểm tra những đường đi thực tế:

- Kết nối tới database, broker hoặc provider.
- Parse và serialize payload.
- Khởi tạo plugin hoặc service provider.
- Đóng/mở resource và connection pool.
- Chạy trong container hoặc runtime giống production.
- Theo dõi log, warning và lỗi linkage.

### 12.4. Test security và license

Khi graph thay đổi, chạy lại dependency audit và license scan. Một phiên bản mới có thể khắc phục CVE nhưng đồng thời kéo thêm package khác hoặc thay đổi license. Cần review cả graph mới.

## 13. Những lỗi thiết kế thường gặp

### 13.1. Dựa vào transitive dependency chưa khai báo

Ứng dụng import package chỉ vì một thư viện khác tình cờ kéo nó vào. Khi dependency cha thay đổi, ứng dụng bị lỗi. Hãy khai báo trực tiếp những package mà mã nguồn trực tiếp sử dụng.

### 13.2. Ép tất cả dependency lên phiên bản mới nhất

Một phiên bản mới có thể phá API hoặc không tương thích với một consumer trong graph. Nâng có căn cứ, kiểm tra release notes và test mọi nhánh bị ảnh hưởng.

### 13.3. Xóa hoặc sửa lockfile mà không review

Regenerate lockfile có thể cập nhật nhiều dependency bắc cầu và thay đổi runtime graph. Review diff và chạy kiểm thử trước khi merge.

### 13.4. Exclude dependency chỉ để hết cảnh báo

Một package bị loại có thể vẫn cần ở runtime. Exclusion phải dựa trên việc xác minh usage và mọi đường dẫn còn lại.

### 13.5. Dùng global override không có thời hạn

Override có thể che giấu việc một thư viện cha chưa tương thích. Ghi rõ lý do, test tương thích, owner và kế hoạch bỏ override.

### 13.6. Chỉ kiểm tra compile

Build thành công không chứng minh runtime nạp đúng class, native library hoặc hành vi. Bổ sung integration và smoke test trong môi trường gần production.

### 13.7. Để dependency type rò rỉ vào domain

Domain hoặc public port phụ thuộc trực tiếp vào kiểu SDK làm tăng phạm vi ảnh hưởng khi nâng thư viện. Chuyển đổi qua adapter và mô hình nội bộ khi đó là ranh giới có ý nghĩa.

## 14. Checklist kiểm soát dependency

- [ ] Đã biết các dependency trực tiếp và các nhánh bắc cầu chưa?
- [ ] Mọi package được mã nguồn import trực tiếp đã được khai báo trực tiếp chưa?
- [ ] Đã biết resolver chọn phiên bản nào và vì sao chưa?
- [ ] Các version range có phản ánh cam kết tương thích và rủi ro thực tế không?
- [ ] Lockfile có được quản lý và review cùng manifest không?
- [ ] Các module có dùng BOM, platform hoặc version catalog khi cần quản lý tập phiên bản chung không?
- [ ] Exclusion hoặc override có căn cứ, test và owner không?
- [ ] Có kiểm tra compile, runtime và artifact cuối cùng không?
- [ ] Public API có tránh làm lộ type của dependency không cần thiết không?
- [ ] Thư viện bên thứ ba có được cô lập qua adapter tại ranh giới phù hợp không?
- [ ] Có dependency audit, license review và kiểm soát registry không?
- [ ] Có quy trình cập nhật, xử lý CVE và loại bỏ ngoại lệ có thời hạn không?
- [ ] Có contract, integration và smoke test sau thay đổi phiên bản không?
- [ ] Diff dependency có giới hạn và giải thích được không?

**Kết luận:** Phụ thuộc bắc cầu là một phần của dependency graph và có thể ảnh hưởng trực tiếp đến build, runtime, bảo mật và hợp đồng của ứng dụng. Hãy dựng đường dẫn nguồn gốc, hiểu quy tắc version resolution, khai báo trực tiếp thư viện mà mã nguồn sử dụng, quản lý lockfile và tập trung phiên bản khi phù hợp. Chỉ override hoặc exclude khi có bằng chứng tương thích, kiểm thử graph cuối cùng và giữ thư viện bên ngoài sau adapter phù hợp. Khi dependency được quản lý có chủ đích, thay đổi một package ít gây tác động dây chuyền và hệ thống dễ bảo trì hơn.

