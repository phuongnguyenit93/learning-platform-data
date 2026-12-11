# Rà soát ngoại lệ kiến trúc theo chủ sở hữu và lý do

Architecture rule giúp giữ ranh giới giữa package và mô-đun: domain không phụ thuộc adapter, application không gọi trực tiếp SDK của nhà cung cấp, module chỉ dùng API được công bố và dependency graph không có chu trình ngoài chủ đích. Tuy nhiên, codebase thực tế đôi khi có một phụ thuộc nằm ngoài quy tắc chung vì một lý do cụ thể: framework cần reflection, mã được sinh tự động, một adapter phải dùng thư viện hạ tầng hoặc một phần legacy chưa thể tách ngay.

Một ngoại lệ kiến trúc chỉ có thể được quản lý an toàn khi biết **ai chịu trách nhiệm, ngoại lệ tồn tại để giải quyết vấn đề gì, phạm vi chính xác ở đâu và khi nào cần xem xét lại**. Nếu chỉ thêm package vào allowlist hoặc bỏ qua toàn bộ rule để build xanh, ngoại lệ sẽ trở thành đường đi mặc định. Các phụ thuộc mới có thể đi qua cùng lối đó mà không ai nhận ra, khiến ranh giới kiến trúc dần mất tác dụng.

Trong thiết kế liên kết lỏng, ngoại lệ cần được xem như một quyết định có chủ sở hữu và vòng đời. Một số ngoại lệ là lựa chọn kiến trúc lâu dài có lý do rõ; số khác là khoản nợ kỹ thuật tạm thời cần kế hoạch loại bỏ. Cả hai đều cần được ghi nhận, giới hạn và rà soát dựa trên bằng chứng.

Sau bài học này, bạn có thể:

- Phân biệt ngoại lệ kiến trúc có chủ đích với vi phạm chưa được xử lý.
- Ghi nhận owner, lý do, phạm vi, rủi ro và biện pháp kiểm soát cho từng ngoại lệ.
- Đánh giá ngoại lệ lâu dài và ngoại lệ tạm thời theo tiêu chí phù hợp.
- Giới hạn allowlist trong architecture test để không mở rộng quyền phụ thuộc ngoài dự kiến.
- Rà soát ngoại lệ theo lịch, khi owner hoặc kiến trúc thay đổi và trước khi hết hạn.
- Đóng ngoại lệ bằng cách loại bỏ dependency, cập nhật quy tắc hoặc phê duyệt lại quyết định có căn cứ.

## 1. Vì sao cần quản lý ngoại lệ?

Một quy tắc kiến trúc thường mô tả điều kiện đúng cho phần lớn codebase. Ví dụ:

- Domain không phụ thuộc Spring, JPA hoặc adapter.
- Application chỉ phụ thuộc domain và các port mà nó sở hữu.
- Adapter triển khai port, không để application import implementation cụ thể.
- Module khác chỉ truy cập package API đã công bố.
- Package trong cùng một layer không tạo dependency cycle.

Nhưng có những tình huống cần được đánh giá riêng. Một adapter persistence có thể cần annotation JPA; module dùng reflection có thể cần mở một package cho framework; mã sinh tự động có thể tham chiếu runtime API; một module legacy có thể chưa thể tách dependency ngay trong một lần phát hành.

Nếu cấm mọi ngoại lệ, nhóm có thể tạo workaround khó kiểm soát hoặc trì hoãn thay đổi cần thiết. Nếu cho phép ngoại lệ không giới hạn, architecture rule chỉ còn là hình thức. Quản lý ngoại lệ tạo một cơ chế cân bằng: cho phép trường hợp có lý do, giữ phạm vi nhỏ và yêu cầu người chịu trách nhiệm theo dõi tác động.

```mermaid
flowchart TD
    Violation[Architecture rule phát hiện dependency] --> Assess[Đánh giá nhu cầu và tác động]
    Assess -->|Không có lý do hợp lệ| Fix[Sửa dependency theo kiến trúc]
    Assess -->|Có lý do và kiểm soát được| Record[Ghi ngoại lệ và owner]
    Record --> Limit[Giới hạn source, target và rule]
    Limit --> Review[Rà soát theo mốc hoặc sự kiện]
    Review -->|Không còn cần| Remove[Loại bỏ ngoại lệ]
    Review -->|Vẫn cần, có bằng chứng| Renew[Phê duyệt lại có thời hạn/lý do]
    Renew --> Review
```

Ngoại lệ không có nghĩa là kiến trúc không còn quan trọng. Nó là quyết định rằng trong một phạm vi xác định, lợi ích hoặc ràng buộc cụ thể được ưu tiên hơn quy tắc chung, cùng với trách nhiệm kiểm soát hệ quả.

## 2. Phân biệt ngoại lệ được chấp nhận và vi phạm chưa xử lý

Hai trạng thái này có thể nhìn giống nhau trong dependency graph nhưng khác nhau về trách nhiệm.

| Trạng thái | Đặc điểm | Cách xử lý |
|---|---|---|
| Vi phạm chưa xử lý | Dependency trái quy tắc, chưa có đánh giá hoặc owner | Tạo việc sửa và không tự động đưa vào allowlist |
| Ngoại lệ tạm thời | Có lý do hiện tại, phạm vi nhỏ, có owner và mốc xem lại | Theo dõi như technical debt có thời hạn |
| Ngoại lệ kiến trúc lâu dài | Được chấp nhận như một phần thiết kế, có lý do và owner ổn định | Ghi quyết định kiến trúc, giữ giới hạn và rà soát khi bối cảnh đổi |
| Ngoại lệ đã hết hiệu lực | Hết thời hạn, owner rời trách nhiệm hoặc lý do không còn đúng | Đánh giá lại; loại bỏ hoặc phê duyệt lại trước khi tiếp tục |

Không nên biến mọi violation cũ thành ngoại lệ chỉ vì sửa chúng khó. Một dependency tồn tại lâu không tự động trở thành hợp lệ. Cần xem nó có thật sự phục vụ nhu cầu kiến trúc, có thể được thay bằng port/adapter không và chi phí duy trì rủi ro là gì.

Ngược lại, một dependency được thiết kế có chủ đích cũng không nên bị coi là lỗi chỉ vì không khớp một rule quá đơn giản. Khi đó, cần điều chỉnh cách biểu diễn rule để phân biệt boundary được phép với dependency ngoài dự kiến, thay vì tắt rule rộng rãi.

## 3. Owner là ai và chịu trách nhiệm điều gì?

Mỗi ngoại lệ cần một owner có khả năng theo dõi và đưa ra quyết định. Owner thường là team sở hữu module hoặc thành phần tạo ra dependency. Với ngoại lệ ảnh hưởng nhiều module, có thể cần một owner chính và các bên đồng sở hữu/được tham vấn.

Owner chịu trách nhiệm:

- Giải thích nhu cầu và lý do của dependency.
- Xác định code, package, module và rule bị ảnh hưởng.
- Đánh giá rủi ro đối với khả năng thay đổi, test, bảo mật và vận hành.
- Duy trì biện pháp kiểm soát và kiểm thử liên quan.
- Theo dõi thời hạn hoặc điều kiện xem xét lại.
- Đề xuất loại bỏ, thu hẹp hoặc tiếp tục ngoại lệ khi có bằng chứng.
- Chuyển giao ownership khi team hoặc cấu trúc module thay đổi.

Owner không nhất thiết là người viết dòng code ban đầu. Một cá nhân có thể làm đầu mối kỹ thuật, nhưng trách nhiệm nên gắn với team hoặc đơn vị sở hữu module để ngoại lệ không bị bỏ quên khi nhân sự thay đổi.

Nếu không xác định được owner, ngoại lệ chưa sẵn sàng để được chấp nhận. Không nên ghi `team TBD`, `developer` hoặc `anyone` rồi coi đó là ownership hoàn chỉnh. Hãy tìm team chịu trách nhiệm về source package hoặc module và yêu cầu họ xác nhận.

## 4. Ghi lý do cụ thể, không ghi lời giải thích chung chung

Lý do phải trả lời được câu hỏi: tại sao dependency này cần tồn tại và vì sao giải pháp ít coupling hơn chưa phù hợp trong bối cảnh hiện tại?

Lý do yếu:

- “Cho tiện.”
- “Code đã chạy như vậy từ trước.”
- “Framework yêu cầu.”
- “Nếu bỏ thì build lỗi.”
- “Chưa có thời gian refactor.”

Những câu trên không nêu được điều kiện kỹ thuật, phạm vi hay hệ quả. Nếu framework thật sự yêu cầu một dependency, cần chỉ rõ capability nào cần, package nào bị ảnh hưởng và framework không có cách cấu hình hẹp hơn hay không.

Lý do tốt hơn có cấu trúc:

1. **Nhu cầu:** thao tác hoặc capability nào cần dependency này?
2. **Bối cảnh:** module, framework hoặc ràng buộc vận hành nào tạo ra nhu cầu?
3. **Phương án đã xem xét:** port, adapter, mapping, reflection boundary hoặc thay đổi cấu trúc nào đã được cân nhắc?
4. **Vì sao chưa chọn:** chi phí, giới hạn kỹ thuật hoặc rủi ro nào khiến phương án khác chưa phù hợp?
5. **Tác động:** phần nào sẽ bị ảnh hưởng nếu dependency thay đổi hoặc không còn hoạt động?

Ví dụ: “Persistence adapter cần `jakarta.persistence` để ánh xạ entity và thực hiện repository qua ORM. Dependency được giới hạn trong package `adapter.persistence`; domain model không mang annotation JPA và application chỉ gọi port `OrderRepository`. Khi thay ORM, chỉ adapter cần thay đổi.” Đây là lý do có phạm vi và cách kiểm soát rõ.

## 5. Những thông tin tối thiểu của một hồ sơ ngoại lệ

Một hồ sơ đủ để review cần ghi nhận các trường sau. Có thể lưu trong ADR, issue, hệ thống quản lý kiến trúc hoặc metadata mà nhóm đang dùng; bài học này không yêu cầu một định dạng file cụ thể.

| Trường | Nội dung cần ghi |
|---|---|
| ID | Mã duy nhất để tham chiếu trong review, CI và trao đổi |
| Rule | Quy tắc kiến trúc nào được miễn hoặc điều chỉnh |
| Source | Package/class/module khởi tạo dependency |
| Target | Package/module/API mà source được phép phụ thuộc |
| Owner | Team chịu trách nhiệm; có thể kèm đầu mối kỹ thuật |
| Rationale | Nhu cầu, bối cảnh và lý do chọn phương án này |
| Alternatives | Phương án ít coupling hơn đã cân nhắc và lý do chưa chọn |
| Risk | Tác động nếu dependency thay đổi hoặc bị lạm dụng |
| Controls | Biện pháp giới hạn và kiểm tra bù trừ |
| Status | Proposed, accepted, temporary, expired, removed hoặc trạng thái tương đương |
| Created/reviewed | Thời điểm tạo và lần rà soát gần nhất |
| Review/expiry | Ngày xem lại hoặc điều kiện khiến ngoại lệ hết hiệu lực |
| Evidence | ADR, issue, test, metric hoặc tài liệu hỗ trợ quyết định |

Không phải ngoại lệ nào cũng cần một tài liệu dài. Nhưng không nên bỏ owner, phạm vi, lý do, rủi ro và cách xem lại. Nếu thiếu các thông tin này, người review sau không thể biết ngoại lệ còn đúng hay chỉ là dấu vết của một quyết định cũ.

## 6. Giới hạn phạm vi source và target

Ngoại lệ cần xác định chính xác dependency nào được phép. Tránh các mô tả rộng như:

- “Toàn bộ application được import infrastructure.”
- “Package `common` được phép dùng mọi framework.”
- “Bỏ qua rule cho module orders.”
- “Cho phép mọi class trong module A phụ thuộc module B.”

Hãy ghi phạm vi hẹp nhất có thể: class hoặc package source, target package/API, loại dependency và rule cụ thể. Nếu chỉ một adapter cần thư viện persistence, không mở quyền cho toàn bộ domain hoặc application.

Ví dụ phạm vi:

```text
Rule: DomainMustNotDependOnPersistenceFramework
Source: com.acme.orders.adapter.persistence.. 
Target: jakarta.persistence.. 
Purpose: ORM mapping inside persistence adapter
```

Ví dụ trên chỉ minh họa một dependency được phép ở persistence adapter. Nếu rule ban đầu cấm toàn bộ namespace `jakarta.persistence` ở mọi package, cần điều chỉnh rule để thể hiện rõ package adapter được phép dùng, còn domain vẫn bị cấm. Không nên thêm toàn bộ `jakarta.persistence..` vào allowlist chung.

Phạm vi cũng cần tránh mơ hồ về dependency bắc cầu. Nếu source import một API facade nhưng facade lại công khai kiểu vendor trong chữ ký, consumer có thể vẫn bị coupling với vendor. Review cần xem cả public surface, không chỉ một dòng import.

## 7. Đánh giá rủi ro trước khi chấp nhận

Rủi ro phụ thuộc vào mức độ lan rộng và mức độ khó đảo ngược của dependency. Một ngoại lệ nhỏ trong adapter thường ít ảnh hưởng hơn việc domain phụ thuộc vào framework hoặc nhiều module truy cập trực tiếp database của nhau.

Các câu hỏi đánh giá:

- Dependency có làm lộ kiểu hoặc annotation của framework qua public API không?
- Có khiến module khác phụ thuộc vào implementation nội bộ không?
- Có tạo package/module cycle hoặc làm khó build độc lập không?
- Khi nâng cấp target, bao nhiêu source/module cần thay đổi?
- Dependency có thêm rủi ro bảo mật, quyền truy cập hoặc dữ liệu nhạy cảm không?
- Test hiện tại có thể thay dependency bằng fake hoặc stub không?
- Nếu target chậm hoặc không sẵn sàng, lỗi có lan sang chức năng khác không?
- Có thể thu hẹp bằng adapter, facade, port hoặc mapping không?

Một cách đánh giá đơn giản:

| Mức | Dấu hiệu | Cách xử lý |
|---|---|---|
| Thấp | Phạm vi nhỏ, target ổn định, không lộ qua API và có test | Có thể chấp nhận với owner và review định kỳ |
| Trung bình | Ảnh hưởng một số consumer hoặc làm tăng chi phí nâng cấp | Cần controls, mốc xem lại và kế hoạch giảm coupling |
| Cao | Làm đảo hướng dependency, tạo cycle, lộ framework vào domain hoặc mở rộng nhiều module | Ưu tiên sửa kiến trúc; chỉ xem xét ngoại lệ ngắn hạn có phê duyệt rõ |

Không nên dùng điểm số rủi ro như một công thức tự động. Mức đánh giá cần giải thích bằng tác động thực tế và được owner cùng người chịu trách nhiệm kiến trúc thống nhất.

## 8. Biện pháp kiểm soát bù trừ

Khi chưa thể loại bỏ ngoại lệ, cần giảm khả năng nó lan rộng. Controls phải phù hợp với loại dependency.

Một số ví dụ:

- **Adapter boundary:** giới hạn import framework trong adapter, chuyển dữ liệu sang domain type trước khi đi vào application.
- **Public API nhỏ:** không export class nội bộ hoặc kiểu vendor qua chữ ký public.
- **Contract test:** kiểm tra implementation adapter tuân thủ port mà application sở hữu.
- **Architecture test:** cấm mọi source khác ngoài package được miễn trừ sử dụng target.
- **Version constraint:** khóa hoặc kiểm soát version của dependency dễ gây breaking change.
- **Isolation test:** xác minh lỗi dependency không làm ảnh hưởng workload không liên quan.
- **Documentation:** ghi semantics và giới hạn của ngoại lệ trong ADR hoặc tài liệu module.
- **Monitoring:** theo dõi metric nếu ngoại lệ tạo phụ thuộc runtime hoặc ảnh hưởng vận hành.

Controls cần có bằng chứng. Viết “đã review” mà không có test, rule hoặc quyết định được lưu lại không đủ để bảo vệ boundary lâu dài.

## 9. Phân biệt ngoại lệ lâu dài và ngoại lệ tạm thời

### Ngoại lệ kiến trúc lâu dài

Một số dependency là một phần hợp lý của kiến trúc. Ví dụ, adapter persistence cần ORM; adapter HTTP cần framework web; bootstrap cần Spring để tạo bean. Nếu dependency nằm đúng boundary và được thiết kế rõ, nó có thể là quyết định lâu dài.

Ngoại lệ lâu dài cần:

- Owner là team sở hữu boundary.
- Rationale mô tả vai trò của dependency trong kiến trúc.
- Source/target được giới hạn và kiểm tra.
- Public API không làm lộ implementation ngoài ý muốn.
- Có điều kiện xem lại khi framework, module hoặc kiến trúc thay đổi.

Không nhất thiết phải đặt ngày hết hạn ngắn cho một quyết định ổn định, nhưng vẫn cần trigger review như thay framework, thay build module, mở rộng consumer hoặc xuất hiện API mới.

### Ngoại lệ tạm thời

Một ngoại lệ tạm thời thường đại diện cho khoản nợ kỹ thuật: dependency đang tồn tại vì việc refactor cần nhiều bước hoặc phải tương thích với hệ thống legacy.

Nó cần thêm:

- Ngày hết hạn hoặc mốc xem lại cụ thể.
- Công việc tiếp theo và tiêu chí hoàn tất.
- Owner chịu trách nhiệm đưa ngoại lệ về trạng thái bình thường.
- Biện pháp không cho dependency lan rộng trong thời gian chờ.
- Điều kiện nâng cấp nếu không thể hoàn thành đúng hạn.

Nếu hết hạn mà chưa sửa được, không nên tự động gia hạn. Owner cần trình bày bằng chứng mới, đánh giá lại rủi ro và nhận quyết định tiếp tục. Việc gia hạn nhiều lần mà không thay đổi kế hoạch là dấu hiệu ngoại lệ đang bị dùng để che nợ kỹ thuật.

## 10. Ví dụ: ngoại lệ hợp lệ cho persistence adapter

Giả sử architecture rule yêu cầu domain không phụ thuộc JPA. `JpaOrderRepository` nằm trong `adapter.persistence` cần `jakarta.persistence` để khai báo entity và mapping.

Dependency này không phải lý do để cho phép domain import JPA. Ranh giới hợp lý là:

```mermaid
flowchart LR
    Domain[Domain model] --> Port[OrderRepository port]
    Adapter[Persistence adapter] --> Port
    Adapter --> JPA[JPA / ORM]
```

Port thuộc application/domain và chỉ dùng domain types. Adapter dùng JPA ở bên ngoài rồi chuyển đổi sang domain object. Nếu rule cho phép adapter dùng JPA, đó là một phần kiến trúc đã định nghĩa; không nhất thiết phải ghi như waiver cho vi phạm.

Nếu rule hiện tại cấm JPA trên toàn bộ codebase, nên sửa rule để phân biệt layer thay vì thêm một ngoại lệ mơ hồ cho “module orders”. Một ngoại lệ cụ thể có thể được ghi nhận khi có một class migration hoặc integration nằm ngoài adapter thông thường nhưng cần dùng JPA trong thời gian giới hạn.

Điểm cần nhớ: không gọi một dependency đúng boundary là “vi phạm” chỉ vì rule quá thô. Hãy sửa mô hình rule trước khi tạo waiver, để danh sách ngoại lệ chỉ chứa những trường hợp thực sự nằm ngoài chính sách.

## 11. Ví dụ: ngoại lệ tạm thời cho module legacy

Giả sử `legacy.invoice` đang import trực tiếp `com.vendor.tax.TaxClient`. Kiến trúc mới yêu cầu module application gọi `TaxCalculationPort`, còn vendor client được đặt trong adapter. Việc di chuyển cần thay nhiều caller nên chưa thể hoàn thành trong một release.

Một ngoại lệ tạm thời có thể được ghi nhận như sau:

```yaml
id: ARCH-EX-014
rule: ApplicationMustNotDependOnVendorSdk
source: com.acme.legacy.invoice.. 
target: com.vendor.tax.. 
owner: team-invoice
status: temporary
rationale: >-
  Luồng hóa đơn legacy đang dùng TaxClient trực tiếp. Tách adapter cần
  chuyển đổi ba caller và xác minh lại quy tắc làm tròn thuế.
scope:
  allowed_source: com.acme.legacy.invoice.TaxCalculationFacade
  allowed_target: com.vendor.tax.TaxClient
controls:
  - Không cho package khác import vendor SDK.
  - Contract test giữ kết quả tính thuế hiện hành.
  - Dependency chỉ được gọi qua facade được chỉ định.
review_owner: team-invoice
review_by: 2027-01-31
removal_condition: Tất cả caller dùng TaxCalculationPort.
```

Đây là ví dụ minh họa hồ sơ, không phải yêu cầu tạo file YAML trong module. Trong triển khai thực tế, lưu hồ sơ ở hệ thống ADR/issue hoặc cơ chế quản lý ngoại lệ đã được nhóm thống nhất.

Ngoại lệ này có phạm vi source hẹp, target rõ, owner xác định, lý do có thể kiểm chứng và điều kiện loại bỏ. Nếu một class khác bắt đầu import `com.vendor.tax` trực tiếp, architecture test vẫn phải phát hiện vi phạm.

## 12. Rà soát ngoại lệ theo owner

Rà soát không nên chỉ kiểm tra trường `expiresAt`. Owner cần xác nhận ngoại lệ còn phục vụ nhu cầu ban đầu và controls vẫn hoạt động.

Trong mỗi lần review, hãy hỏi:

1. Owner hiện tại có còn sở hữu source/module không?
2. Lý do ban đầu còn đúng không?
3. Phạm vi source và target có bị mở rộng không?
4. Có consumer hoặc module mới phụ thuộc vào ngoại lệ không?
5. Rủi ro đã thay đổi do nâng framework, thay vendor hoặc thay kiến trúc không?
6. Các controls và architecture tests có còn chạy và có hiệu lực không?
7. Phương án thay thế trước đây chưa khả thi nay đã khả thi chưa?
8. Có bằng chứng về tiến độ loại bỏ nếu ngoại lệ tạm thời không?
9. Có cần đổi owner hoặc chuyển giao trách nhiệm không?
10. Quyết định tiếp theo là giữ, thu hẹp, loại bỏ hay trình phê duyệt lại?

Kết quả review nên được ghi lại ngắn gọn: ngày, người/team review, bằng chứng, quyết định và hành động tiếp theo. Không cần lặp lại toàn bộ ADR nếu không có thay đổi; cần để người khác hiểu vì sao ngoại lệ tiếp tục tồn tại.

## 13. Khi nào cần kích hoạt review ngoài lịch?

Ngoài chu kỳ định kỳ, có những sự kiện cần rà soát ngay:

- Owner hoặc team sở hữu module thay đổi.
- Source package được chia lại hoặc chuyển sang module khác.
- Target dependency được nâng major version hoặc bị deprecate.
- Framework thay đổi cách reflection, proxy hoặc module access.
- Một package mới bắt đầu dùng dependency đã được miễn trừ.
- Public API bắt đầu làm lộ kiểu của target.
- Architecture test bị sửa, disable hoặc thêm ignore pattern.
- Xuất hiện incident liên quan dependency hoặc lỗi lan truyền.
- Ngoại lệ tạm thời sắp hết hạn hoặc điều kiện loại bỏ đã đạt.
- Một module được tách thành service/library độc lập.

Review theo sự kiện giúp phát hiện ngoại lệ đã lỗi thời trước khi nó trở thành một ràng buộc khó tháo gỡ.

## 14. Thiết kế allowlist trong architecture test

Allowlist có thể cần thiết để một số package được dùng dependency mà rule chung cấm. Nhưng allowlist phải biểu diễn đúng trường hợp ngoại lệ, không trở thành một danh sách package được tự do import mọi thứ.

Ví dụ rule chung:

```java
@ArchTest
static final ArchRule domainMustNotDependOnSpring =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("org.springframework..");
```

Nếu một class migration nằm trong domain package vì lý do lịch sử và được chấp nhận tạm thời, không nên thêm toàn bộ `..domain..` vào allowlist. Hãy cân nhắc di chuyển class ra package migration; nếu chưa thể, giới hạn ngoại lệ đến class cụ thể và ghi rõ owner/lý do trong hồ sơ.

Một nguyên tắc quan trọng là rule phải tiếp tục chặn mọi dependency khác. Có thể tổ chức test riêng cho trường hợp được phép và test cấm phần còn lại, hoặc dùng predicate hẹp để loại trừ đúng source class. Cú pháp cụ thể tùy API của công cụ; cần xác minh rule thực sự chỉ bỏ qua đúng cạnh dependency được chấp nhận.

Không nên dùng các cách sau:

- Bỏ qua toàn bộ package source vì một class có ngoại lệ.
- Thêm toàn bộ namespace target vào danh sách được phép cho mọi package.
- Tắt architecture test khi có violation.
- Dùng ignore pattern không có giải thích hoặc owner.
- Chỉ kiểm tra package name mà không xem dependency bắc cầu qua public API.

## 15. Phân biệt sửa rule và tạo waiver

Đôi khi violation cho thấy rule đang mô hình hóa kiến trúc sai. Ví dụ, rule cấm mọi adapter phụ thuộc application, trong khi kiến trúc ports and adapters yêu cầu adapter triển khai application port. Đây không phải lý do để tạo ngoại lệ cho từng adapter; cần sửa rule để phản ánh hướng dependency đúng.

Hãy phân biệt:

| Tình huống | Hành động phù hợp |
|---|---|
| Rule mô tả sai kiến trúc đã thống nhất | Sửa rule và cập nhật tài liệu kiến trúc |
| Dependency đúng boundary nhưng rule quá rộng | Thu hẹp/điều chỉnh rule theo layer |
| Một source cụ thể cần quyền vượt rule vì ràng buộc tạm thời | Tạo waiver có owner, phạm vi và hạn review |
| Dependency không có lý do hợp lệ | Sửa code; không tạo waiver |
| Ngoại lệ cũ không còn cần | Xóa dependency/allowlist và đóng hồ sơ |

Nếu mọi module đều cần một ngoại lệ giống nhau, đó có thể là dấu hiệu rule sai hoặc abstraction chưa được đặt đúng chỗ. Không nên nhân bản hàng chục waiver thay vì sửa thiết kế chung.

## 16. Owner thay đổi hoặc không còn hoạt động

Ngoại lệ có thể bị bỏ quên khi team tái cơ cấu, module chuyển owner hoặc người đầu mối rời dự án. Vì vậy, ownership cần gắn với đơn vị chịu trách nhiệm source/module và có quy trình chuyển giao.

Khi owner thay đổi:

- Chuyển hồ sơ tới team mới sở hữu module.
- Xác nhận team mới hiểu rationale và controls.
- Kiểm tra mốc review/expiry còn hợp lý.
- Cập nhật contact/owner trong hệ thống quản lý.
- Nếu không có team nhận ownership, đánh dấu cần quyết định kiến trúc thay vì tự động giữ ngoại lệ.

Một danh sách waiver không có owner hiện hành là một dạng rủi ro vận hành. Nó có thể khiến một dependency nhạy cảm tồn tại nhiều năm mà không ai biết tại sao.

## 17. Ưu tiên xử lý khi có nhiều ngoại lệ

Không phải ngoại lệ nào cũng có mức ưu tiên như nhau. Có thể ưu tiên dựa trên tác động và khả năng lan rộng:

- Ngoại lệ làm domain phụ thuộc framework hoặc vendor SDK.
- Ngoại lệ tạo dependency cycle giữa module.
- Ngoại lệ mở package nội bộ hoặc dữ liệu nhạy cảm cho nhiều consumer.
- Ngoại lệ ảnh hưởng build/release độc lập hoặc làm tăng rủi ro runtime.
- Ngoại lệ không có owner hoặc đã quá hạn.
- Ngoại lệ có nhiều consumer mới phụ thuộc vào nó.

Một backlog ngoại lệ nên giúp nhóm nhìn thấy xu hướng: số lượng đang tăng hay giảm, package nào tập trung nhiều ngoại lệ, rule nào liên tục bị vi phạm và owner nào cần hỗ trợ. Đừng chỉ đo số lượng; một ngoại lệ lớn có thể nguy hiểm hơn nhiều ngoại lệ nhỏ.

## 18. Quy trình chấp nhận một ngoại lệ mới

Khi một architecture test phát hiện dependency và người phát triển cho rằng cần ngoại lệ, hãy thực hiện:

1. **Xác nhận violation.** Kiểm tra source, target và rule thực sự bị vi phạm.
2. **Xác định owner.** Tìm team sở hữu source/module và người chịu trách nhiệm kiến trúc liên quan.
3. **Mô tả nhu cầu.** Nêu capability cần, bối cảnh và lý do dependency phải tồn tại.
4. **Đánh giá phương án thay thế.** Xem xét port, adapter, mapping, event, API công khai hoặc di chuyển class.
5. **Định phạm vi.** Ghi source, target, loại dependency và rule chính xác.
6. **Đánh giá rủi ro.** Xem tác động lên coupling, testability, security, build và vận hành.
7. **Đặt controls.** Giới hạn import, bổ sung contract/architecture test và monitoring nếu cần.
8. **Chọn vòng đời.** Xác định đây là quyết định lâu dài hay waiver tạm thời có hạn.
9. **Review và ghi quyết định.** Owner cùng người có trách nhiệm kiến trúc chấp nhận hoặc từ chối dựa trên bằng chứng.
10. **Cập nhật kiểm tra tự động.** Chỉ thêm ngoại lệ hẹp sau khi hồ sơ được chấp nhận; xác minh rule vẫn chặn các trường hợp khác.

Việc tạo waiver không nên là bước đầu tiên để làm CI xanh. Trước hết cần xác định dependency có hợp lý và có cách biểu diễn boundary tốt hơn không.

## 19. Quy trình rà soát định kỳ

Một lần review định kỳ có thể đi theo trình tự:

1. Lấy danh sách ngoại lệ đang active và sắp hết hạn.
2. Nhóm theo owner, rule, source package và target dependency.
3. Xác minh owner hiện tại và trạng thái module.
4. Kiểm tra phạm vi thực tế so với hồ sơ ban đầu.
5. Đọc test/metric/incident liên quan để đánh giá controls.
6. Kiểm tra thay đổi kiến trúc hoặc phiên bản dependency kể từ lần review trước.
7. Đánh giá phương án loại bỏ hoặc thu hẹp.
8. Quyết định giữ, sửa, gia hạn có lý do hoặc đóng.
9. Cập nhật ADR/issue và mốc review tiếp theo.
10. Xóa allowlist hoặc ignore code khi ngoại lệ đã đóng.

Kết quả review nên có thể truy vết từ architecture test failure tới hồ sơ quyết định và owner. Điều đó giúp reviewer hiểu một dependency được phép vì lý do nào thay vì phải suy luận từ một dòng ignore.

## 20. Đóng ngoại lệ và loại bỏ allowlist

Một ngoại lệ chỉ được coi là đóng khi dependency không còn tồn tại hoặc quy tắc kiến trúc đã được thay đổi có chủ đích và được chấp nhận. Với waiver tạm thời, điều kiện đóng có thể là:

- Caller đã chuyển sang port hoặc public API.
- Adapter mới đã bao bọc dependency cũ.
- Source class đã được di chuyển khỏi package không phù hợp.
- Dependency bắc cầu đã được loại bỏ hoặc quản lý trực tiếp.
- Module đã được tách và dependency graph không còn cycle.
- Test chứng minh hành vi tương đương và rule không còn cần ignore.

Sau khi sửa code:

- Xóa entry allowlist hoặc ignore pattern.
- Chạy lại architecture test trên toàn phạm vi.
- Kiểm tra không còn dependency tương tự ở package khác.
- Cập nhật hồ sơ với ngày đóng và bằng chứng.
- Giữ lịch sử quyết định để người sau hiểu tại sao dependency từng tồn tại.

Không để một waiver đã đóng vẫn nằm trong allowlist “phòng khi cần”. Allowlist cũ làm giảm khả năng phát hiện regression và có thể bị sử dụng lại mà không qua review.

## 21. Các dấu hiệu ngoại lệ đang mất kiểm soát

Hãy xem xét lại quy trình nếu thấy:

- Allowlist tăng sau mỗi lần CI thất bại nhưng không có hồ sơ tương ứng.
- Nhiều ngoại lệ dùng cùng lý do chung như “legacy” hoặc “framework requirement”.
- Owner trống, không còn thuộc team hiện tại hoặc không biết ngoại lệ.
- Waiver tạm thời liên tục được gia hạn mà không có tiến độ.
- Một ngoại lệ cho phép toàn package hoặc toàn namespace dù nhu cầu chỉ thuộc một class.
- Architecture test bị tắt hoặc nới lỏng để giải quyết deadline.
- Không có metric về số ngoại lệ active, expired và removed.
- Team không thể giải thích vì sao một dependency được phép.

Những dấu hiệu này cho thấy exception management đang trở thành cách hợp thức hóa dependency thay vì bảo vệ boundary. Cần xem lại rule, quy trình review và trách nhiệm owner.

## 22. Đo lường chất lượng quản lý ngoại lệ

Một số chỉ số có thể giúp theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Số ngoại lệ active theo rule/module | Xác định khu vực tập trung coupling |
| Tỷ lệ ngoại lệ có owner hiện hành | Đo khả năng chịu trách nhiệm |
| Số ngoại lệ tạm thời quá hạn | Nhận diện technical debt bị bỏ quên |
| Thời gian trung bình từ tạo tới đóng | Cho biết tốc độ xử lý ngoại lệ tạm thời |
| Số lần gia hạn | Phát hiện ngoại lệ không có kế hoạch thực tế |
| Số dependency mới đi qua allowlist | Phát hiện phạm vi ngoại lệ đang lan rộng |
| Số ngoại lệ bị đóng sau refactor | Đo khả năng giảm coupling |

Không tối ưu chỉ số bằng cách đóng waiver trên giấy hoặc giảm số lượng bằng cách gộp chúng thành một ngoại lệ rộng. Cần đánh giá cả chất lượng phạm vi, controls và bằng chứng rằng dependency đã được xử lý.

## 23. Kiểm thử quy trình ngoại lệ

Quản lý ngoại lệ cũng cần được kiểm tra như một phần của kiến trúc:

- Một dependency nằm trong phạm vi được chấp nhận không làm CI thất bại.
- Một dependency mới nằm ngoài phạm vi vẫn làm architecture test thất bại.
- Ngoại lệ hết hạn hoặc bị đánh dấu inactive không còn được allowlist.
- Thay đổi source package hoặc target package khiến rule đánh giá lại đúng.
- Đóng ngoại lệ và xóa ignore không làm lộ dependency ngoài dự kiến ở nơi khác.
- Owner/rationale được liên kết với rule hoặc hồ sơ để reviewer truy vết được.

Với allowlist được quản lý bằng cấu hình, có thể viết test kiểm tra tính hợp lệ của manifest: ID duy nhất, owner không rỗng, scope không quá rộng, trạng thái hợp lệ và ngày review không quá hạn. Không cần tạo một hệ thống phức tạp nếu nhóm chỉ có vài ngoại lệ; điều quan trọng là quy trình không phụ thuộc vào trí nhớ cá nhân.

## 24. Ví dụ tổng hợp: review một ngoại lệ framework

Một package `com.acme.orders.domain` có class `LegacyOrderMapper` dùng `org.springframework.beans.BeanUtils`. Architecture test cấm domain phụ thuộc Spring. Team đề xuất thêm toàn bộ `org.springframework..` vào allowlist vì “mapper cần framework”.

Review nên đặt câu hỏi:

1. Mapper có thật sự thuộc domain hay là adapter chuyển đổi persistence/transport model?
2. Nó có thể dùng constructor mapping hoặc mapper thuần Java không?
3. Có lý do nào khiến mapping phải phụ thuộc Spring ở domain không?
4. Nếu chưa thể di chuyển ngay, có thể giới hạn exception tới một class duy nhất không?
5. Ai sở hữu class và kế hoạch chuyển nó ra adapter là gì?

Một quyết định hợp lý có thể là chuyển mapper sang `adapter.mapping`, nơi Spring dependency được phép; domain chỉ giữ model và invariant. Nếu việc chuyển cần thời gian, waiver tạm thời chỉ cho phép class `LegacyOrderMapper` tham chiếu API `BeanUtils`, có owner team-orders, issue migration và mốc review. Các class domain khác vẫn bị rule chặn.

Sau migration, xóa waiver, chạy lại architecture test và ghi nhận bằng chứng. Không giữ allowlist cũ chỉ vì nó đã tồn tại trong nhiều release.

## 25. Checklist review một ngoại lệ

Trước khi chấp nhận hoặc gia hạn, người review có thể xác nhận:

- [ ] Rule bị vi phạm được nêu chính xác.
- [ ] Source và target được giới hạn tới package/class/module cụ thể.
- [ ] Owner hiện hành đã xác nhận trách nhiệm.
- [ ] Rationale giải thích nhu cầu và bối cảnh kỹ thuật.
- [ ] Phương án ít coupling hơn đã được cân nhắc.
- [ ] Rủi ro đối với API, testability, security, build và vận hành đã được đánh giá.
- [ ] Controls và architecture tests được xác định.
- [ ] Ngoại lệ tạm thời có hạn review và điều kiện loại bỏ.
- [ ] Ngoại lệ lâu dài có trigger review khi kiến trúc thay đổi.
- [ ] Allowlist không mở rộng quyền cho source/target khác.
- [ ] Quyết định và bằng chứng có thể truy vết.

Checklist là hỗ trợ cho quyết định, không thay thế việc hiểu dependency thực tế. Nếu một mục quan trọng chưa trả lời được, cần bổ sung thông tin trước khi chấp nhận.

## Ghi nhớ

Ngoại lệ kiến trúc cần có owner, lý do cụ thể, phạm vi source/target, rủi ro, controls và thời điểm hoặc điều kiện xem lại. Phân biệt quyết định kiến trúc lâu dài với waiver tạm thời; waiver tạm thời cần kế hoạch và điều kiện đóng. Trước khi tạo ngoại lệ, xác minh rule có mô tả đúng kiến trúc không và dependency có thể được đưa về boundary phù hợp bằng port, adapter hoặc mapping không. Allowlist phải hẹp để chỉ cho phép đúng cạnh dependency đã được review, còn các trường hợp mới vẫn bị architecture test phát hiện. Rà soát theo lịch và khi owner, module, framework hoặc dependency thay đổi; khi không còn cần, xóa dependency cùng ignore/allowlist và lưu bằng chứng đóng. Quản lý ngoại lệ theo owner và lý do giúp giữ ranh giới kiến trúc có thể giải thích, kiểm thử và tiến hóa thay vì để các trường hợp đặc biệt âm thầm trở thành coupling mặc định.
