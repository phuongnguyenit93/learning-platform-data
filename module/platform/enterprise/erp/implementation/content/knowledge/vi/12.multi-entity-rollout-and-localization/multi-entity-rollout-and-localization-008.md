# Kiểm soát phiên bản mẫu chung khi đơn vị đã vận hành cần sửa khác với đơn vị sắp triển khai

## 1. Mục tiêu và bối cảnh triển khai nhiều đơn vị

Trong chương trình ERP nhiều pháp nhân, các đơn vị hiếm khi cùng bắt đầu và kết thúc triển khai vào một thời điểm. Có đơn vị đã go-live và đang xử lý giao dịch thật; đơn vị khác đang UAT; đơn vị tiếp theo mới chuẩn bị chuyển đổi dữ liệu. Trong lúc đó, một đơn vị đang vận hành có thể phát hiện cần sửa workflow, biểu mẫu, báo cáo hoặc tích hợp. Thay đổi này có thể hữu ích cho toàn tập đoàn, chỉ cần cho một địa phương, hoặc là một lỗi cần sửa khẩn cấp. Nếu cập nhật trực tiếp vào mẫu chung mà không quản lý phiên bản, các đơn vị có thể chạy những cấu hình khác nhau mà không ai biết rõ khác nhau ở đâu.

**Kiểm soát phiên bản mẫu chung (global template version control)** là cơ chế quản lý baseline thiết kế, cấu hình, extension, dữ liệu, tích hợp, kiểm thử và tài liệu qua các lần thay đổi; đồng thời xác định phiên bản nào được áp dụng cho từng đơn vị và từng wave rollout. Mục tiêu là giữ được khả năng vận hành ổn định của các đơn vị đã triển khai, cho phép cải tiến có kiểm soát và bảo đảm đơn vị sắp triển khai nhận đúng một phiên bản đã được kiểm chứng.

Bài học thuộc chương **Triển khai nhiều đơn vị và bản địa hóa** của dịch vụ **ERP_IMPLEMENTATION**. Phạm vi dịch vụ gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, quản lý phiên bản template phải nối kết với change control, quản trị localization, release management, migration, regression test, cutover, hypercare và hỗ trợ vận hành.

Sau bài học, người học có thể:

- Phân biệt thay đổi khẩn cấp, sửa lỗi, thay đổi template dùng chung, localization và ngoại lệ tạm thời.
- Xác định phạm vi ảnh hưởng khi một đơn vị đang vận hành cần thay đổi trong lúc đơn vị khác đang chuẩn bị go-live.
- Thiết kế phiên bản global template, localization package, cấu hình site, interface, migration và test suite có liên kết.
- Quy định cách phê duyệt, phát hành, backport, forward-port, trì hoãn hoặc không áp dụng thay đổi cho từng đơn vị.
- Lập ma trận tương thích và kế hoạch regression để nhiều phiên bản cùng tồn tại trong một giai đoạn chuyển tiếp.
- Bảo vệ dữ liệu, kiểm soát tài chính, quyền truy cập và tính liên tục vận hành khi cập nhật ERP.
- Tạo hồ sơ quyết định có thể truy vết từ yêu cầu đến release, đơn vị áp dụng và bằng chứng sau triển khai.

**Nguyên tắc:** baseline đã phát hành phải được nhận diện và tái tạo được; thay đổi phải có lý do, chủ sở hữu, đánh giá ảnh hưởng, kiểm thử, quyết định và kế hoạch áp dụng theo từng đơn vị. Không để một chỉnh sửa production tự động trở thành template mới trước khi được đánh giá và phê duyệt.

## 2. Các khái niệm cần phân biệt

### 2.1. Global template và các lớp cấu hình

Một chương trình ERP nhiều đơn vị thường có nhiều lớp:

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| **Global template baseline** | Thiết kế và cấu hình chung được phê duyệt cho phạm vi tập đoàn | Quy trình P2P, nguyên tắc SoD, group CoA, chuẩn API, KPI nhóm |
| **Country/legal localization package** | Quy tắc hoặc cấu hình theo quốc gia/pháp nhân được xác nhận | Chứng từ, thuế, ngôn ngữ, báo cáo hoặc kết nối địa phương |
| **Entity/site configuration** | Tham số theo pháp nhân, chi nhánh, kho, lịch và cơ cấu tổ chức | Kho, cost center, ngưỡng duyệt được phép cấu hình, lịch làm việc |
| **Extension/integration package** | Thành phần mở rộng và kết nối được quản trị độc lập hoặc theo kiến trúc sản phẩm | Adapter ngân hàng, extension kiểm soát lô, API kết nối WMS |
| **Migration package** | Quy tắc, script và mapping chuyển dữ liệu từ nguồn cũ | Mapping tài khoản, open item, serial, lot và số dư |
| **Test and documentation baseline** | Bộ testcase, tiêu chí nghiệm thu, SOP, runbook và tài liệu gắn với phiên bản | Regression suite, UAT pack, acceptance criteria |

Không phải sản phẩm ERP nào cũng triển khai kỹ thuật theo đúng các lớp này. Đây là mô hình quản trị; phải ánh xạ sang cơ chế tenant, company, configuration set, extension, release package hoặc tài liệu được sản phẩm hỗ trợ.

### 2.2. Phiên bản không chỉ là số build ERP

Một đơn vị có thể đang chạy cùng một phiên bản phần mềm nền nhưng khác global configuration, localization package, extension, interface và migration rule. Vì vậy, hồ sơ phiên bản triển khai nên ghi ít nhất:

- Phiên bản sản phẩm ERP và deployment environment.
- Global template version.
- Localization package version theo pháp nhân.
- Site/entity configuration package version.
- Extension và API contract version.
- Data mapping/migration package version.
- Regression test suite và test evidence version.
- SOP, runbook, training material version.
- Các change request và deviation còn hiệu lực.

Ví dụ: Entity A có thể đang chạy ERP Release 2026.2 + Global Template v2.3 + Local Package V-v1.4 + Interface Pack v3.1; Entity B chuẩn bị go-live với ERP Release 2026.2 + Global Template v2.4 + Local Package B-v1.0 + Interface Pack v3.2. Việc cả hai cùng ghi “ERP 2026.2” không có nghĩa cấu hình và hành vi nghiệp vụ hoàn toàn giống nhau.

### 2.3. Phân biệt version, configuration drift và exception

- **Version hợp lệ:** khác biệt được phát hành, ghi nhận, có lý do và có bộ kiểm thử.
- **Configuration drift:** cấu hình thực tế lệch baseline mà không có change record hoặc đã quá hạn phê duyệt.
- **Approved localization:** biến thể địa phương đã được xác minh, phê duyệt và gắn với version cụ thể.
- **Temporary exception:** khác biệt được chấp thuận trong thời hạn/điều kiện nhất định, có kiểm soát bù và kế hoạch kết thúc.
- **Unmanaged customization:** thay đổi trực tiếp hoặc phát triển riêng không có hồ sơ, owner, version hay phương án hỗ trợ.

Không phải mọi khác biệt giữa các đơn vị đều là drift. Localization có quản trị là biến thể hợp lệ; thay đổi production không được ghi nhận mới là nguy cơ mất kiểm soát.

## 3. Tình huống điển hình: đơn vị đang vận hành cần thay đổi, đơn vị khác sắp go-live

Giả định chương trình có ba đơn vị:

| Đơn vị | Trạng thái | Phiên bản đang dùng hoặc dự kiến |
|---|---|---|
| **Entity A** | Đã go-live, đang xử lý đơn mua, nhận hàng và hóa đơn hằng ngày | Global Template v2.3 |
| **Entity B** | Đang UAT, dự kiến go-live sau 6 tuần | Global Template v2.3 đã được baseline cho wave B |
| **Entity C** | Đang khảo sát và chuẩn bị thiết kế | Chưa chốt template version |

A phát hiện một trường hợp: khi người dùng sửa giá trị đơn mua sau khi đã duyệt, hệ thống vẫn giữ phê duyệt cũ trong một số trường hợp. A đề nghị thay đổi rule để các thay đổi trọng yếu phải duyệt lại. B đang chạy UAT trên workflow hiện tại; C chưa thiết kế chi tiết.

Yêu cầu này có thể là:
1. **Lỗi kiểm soát nghiêm trọng** nếu hành vi hiện tại trái với policy đã duyệt.
2. **Thay đổi quy trình dùng chung** nếu policy chưa yêu cầu và tập đoàn quyết định nâng chuẩn.
3. **Localization/đặc thù entity** nếu chỉ có căn cứ riêng cho A và không áp dụng nơi khác.
4. **Yêu cầu chưa đủ bằng chứng** nếu chưa tái hiện, chưa xác định loại thay đổi trọng yếu và chưa rõ ảnh hưởng.

Mỗi cách phân loại dẫn đến đường phê duyệt và lịch phát hành khác nhau. Không nên kết luận “A cần thì sửa template chung ngay” hoặc “B sắp go-live nên không được sửa gì”. Cần xác định **mức độ rủi ro, tính bắt buộc, khả năng tương thích và chi phí của từng lựa chọn**.

## 4. Phân loại thay đổi trước khi quyết định version

### 4.1. Các loại thay đổi và cách xử lý

| Loại | Dấu hiệu | Đường xử lý điển hình |
|---|---|---|
| **Emergency/security fix** | Có sự cố đang ảnh hưởng dữ liệu, bảo mật, tài chính, vận hành hoặc kiểm soát bắt buộc | Kích hoạt incident/change khẩn; khoanh vùng, đánh giá rủi ro, phê duyệt khẩn theo chính sách, test tối thiểu an toàn và hậu kiểm |
| **Corrective defect fix** | Sản phẩm thực hiện sai so với yêu cầu/baseline đã ký | Defect management, xác định nguyên nhân, sửa, regression và phát hành patch |
| **Global template enhancement** | Cải tiến có giá trị cho nhiều đơn vị hoặc cần áp dụng thống nhất | Template change request, design authority phê duyệt, cập nhật baseline và release train |
| **Localization change** | Khác biệt có căn cứ theo quốc gia/pháp nhân/địa điểm | Local validation, localization package version, test local và regression global |
| **Entity-specific configuration** | Thay đổi nằm trong tham số được phép theo thiết kế | Change record, kiểm tra quyền và dependency, triển khai theo quy trình cấu hình |
| **Temporary exception** | Chưa thể áp dụng template vì chuyển tiếp hoặc phụ thuộc hệ thống cũ | Exception approval, control bù, owner, expiry/sunset và kế hoạch retire |
| **New scope / project change** | Thêm chức năng hoặc thay đổi phạm vi/hợp đồng | Change control dự án, estimate, ngân sách, lịch và phê duyệt chính thức |

### 4.2. Câu hỏi phân loại

1. Hành vi đang thấy có tái hiện được trên phiên bản và cấu hình của đơn vị không?
2. Có trái với yêu cầu, policy, thiết kế hoặc tiêu chí nghiệm thu đã ký không?
3. Có nguy cơ tức thời đối với dữ liệu, tiền, quyền, chất lượng, nghĩa vụ pháp lý hoặc hoạt động sản xuất không?
4. Vấn đề có xảy ra ở các đơn vị khác, hay chỉ do cấu hình/dữ liệu/role của một entity?
5. Thay đổi có phải yêu cầu mới chưa nằm trong baseline không?
6. Có thể giải quyết bằng cấu hình đã được hỗ trợ, đào tạo hoặc thay đổi quy trình không?
7. Có thể trì hoãn đến release kế tiếp mà vẫn giữ kiểm soát an toàn không?

Nếu là sự cố nghiêm trọng, thông báo và containment theo quy trình incident phải chạy ngay; không đợi hoàn tất mọi tài liệu change request. Tuy vậy, hành động khẩn vẫn cần ghi lại, phê duyệt theo quy định và hậu kiểm sau khi ổn định.

### 4.3. Phân biệt bug với change request

| Tình huống | Phân loại gợi ý |
|---|---|
| Hệ thống không chặn người lập tự duyệt trong khi baseline đã quy định chặn | Defect/control failure |
| Baseline không quy định duyệt lại khi sửa giá, nay process owner yêu cầu bổ sung | Change request/enhancement |
| A có cấu hình threshold sai do nhập nhầm | Configuration defect |
| A muốn thêm bước duyệt vì chính sách nội bộ riêng đã xác nhận | Localization/entity-specific change |
| Nhà cung cấp thay đổi hành vi trong bản nâng cấp làm UAT B thất bại | Regression defect/release issue |

Phân loại cần dựa trên baseline, policy và bằng chứng. Không dùng nhãn “enhancement” để hạ mức nghiêm trọng của lỗi kiểm soát; cũng không dùng “bug” để ép một yêu cầu mới vào bảo hành nếu baseline chưa hề bao gồm.

## 5. Thiết kế mô hình version và nguyên tắc bất biến

### 5.1. Versioning cho template và package

Một quy ước minh họa:

**Global Template MAJOR.MINOR.PATCH**

- **MAJOR:** thay đổi có thể phá tương thích quy trình, dữ liệu, API hoặc yêu cầu chuyển đổi; cần kế hoạch migration và phê duyệt rộng.
- **MINOR:** bổ sung năng lực hoặc cấu hình có tương thích ngược theo tiêu chí đã định; có thể áp dụng theo wave.
- **PATCH:** sửa lỗi hoặc cập nhật nhỏ không thay đổi hợp đồng nghiệp vụ đã công bố; vẫn cần regression theo phạm vi.

Ví dụ v2.3.0 → v2.3.1 là patch; v2.3.0 → v2.4.0 là minor; v2.3.0 → v3.0.0 là major. Đây là **quy ước quản trị được đề xuất**, không phải mọi ERP/vendor đều dùng semantic versioning hoặc cho phép nâng từng lớp độc lập.

Localization, interface, migration và test suite nên có version riêng, ví dụ:
- Global Template v2.4.0.
- Local Package Entity A v1.2.1.
- Interface Contract WMS v3.1.
- Migration Mapping v2.0.
- Regression Suite v2.4-R3.

Mỗi release phải có ma trận tương thích, chỉ rõ tổ hợp version đã kiểm chứng.

### 5.2. Baseline đã phát hành phải bất biến

Sau khi baseline v2.3 được phê duyệt cho một wave, không sửa nội dung v2.3 tại chỗ. Nếu cần thay đổi, tạo version mới hoặc patch mới, ghi:
- Thay đổi gì và vì sao.
- Từ version nào sang version nào.
- Đơn vị nào bị ảnh hưởng.
- Các điều kiện trước/sau.
- Dữ liệu và cấu hình nào cần chuyển đổi.
- Test nào phải chạy lại.
- Người phê duyệt và ngày hiệu lực.

Điều này cho phép tái tạo cấu hình đã dùng khi Entity A go-live và giải thích tại sao Entity B đang test một baseline khác. Nếu thay trực tiếp file/cấu hình baseline mà không tăng version, đội dự án không thể biết B đã test bản nào hoặc A cần nhận bản nào.

### 5.3. Pin version theo entity và wave

Mỗi đơn vị phải có một **deployment manifest** ghi rõ các package/version đang chạy hoặc được phép triển khai. Ví dụ:

| Entity | Global template | Localization | Interface | Migration | Test suite |
|---|---|---|---|---|---|
| A – Production | v2.3.1 | A-v1.2.0 | WMS-v3.0 | M-A-v1.4 | Regression-v2.3.1 |
| B – UAT | v2.3.0 | B-v1.0.0 | WMS-v3.0 | M-B-v1.0 | UAT-v2.3.0 |
| C – Design | Candidate v2.4.0 | Pending | Candidate v3.1 | Draft | Draft |

Manifest phải ghi thêm ngày áp dụng, ERP product/build, environment, release ID, change/deviation đang active và người xác nhận. Không triển khai dựa trên câu “đang dùng bản mới nhất” vì điều đó không xác định được một cấu hình cụ thể.

## 6. Quản trị release và quyền quyết định

### 6.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Executive sponsor / steering committee** | Phê duyệt thay đổi lớn về phạm vi, chi phí, rủi ro tập đoàn và thứ tự rollout |
| **Global template owner** | Sở hữu baseline, nguyên tắc thiết kế và lộ trình template |
| **Template design authority / board** | Duyệt thay đổi ảnh hưởng global process, data, architecture, interface và version |
| **Local process owner** | Đề xuất và xác nhận nhu cầu của entity, tham gia UAT và quyết định nghiệp vụ theo quyền |
| **Local legal/tax/accounting specialist** | Xác minh yêu cầu địa phương theo phạm vi chuyên môn |
| **Release manager / PMO** | Lập release calendar, quản lý manifest, change log, dependency và readiness |
| **Solution architect / technical owner** | Đánh giá tương thích, blast radius, migration, security và rollback |
| **QA/test lead** | Xác định regression scope, quản lý defect và evidence |
| **Data/integration owner** | Xác minh mapping, interface, retry, reconciliation và chuyển đổi |
| **Security/internal control** | Đánh giá quyền, SoD, audit, dữ liệu nhạy cảm và kiểm soát bắt buộc |
| **Operations/service owner** | Đánh giá support, monitoring, runbook, SLA, hypercare và lịch vận hành |
| **SI/vendor** | Cung cấp phân tích, build, release note, hỗ trợ nâng cấp và cam kết theo hợp đồng |

### 6.2. RACI tham khảo cho một thay đổi template

| Hoạt động | Global owner/design authority | Local owner | QA/architecture/data/security | Release manager | SI/vendor |
|---|---|---|---|---|---|
| Đăng ký yêu cầu | C | A/R nếu yêu cầu từ local | C | I | C |
| Phân loại bug/change/emergency | A | C | R | C | C |
| Đánh giá global impact | A | C | R | C | R/C |
| Xác nhận yêu cầu địa phương | C | A/R | C (chuyên gia local) | I | C |
| Duyệt baseline/version | A | C | C | R | C |
| Build và cấu hình | C | I | C | I | A/R theo hợp đồng |
| Kiểm thử regression/UAT | C | A/R UAT local | R | C | R |
| Go/no-go release | A theo governance | A cho readiness local theo charter | C | R | C |
| Triển khai và hypercare | C | R | R | A/R điều phối | R |
| Đóng change và cập nhật manifest | A | C | C | R | C |

RACI cần điều chỉnh theo charter và hợp đồng; mỗi hoạt động phải có một người accountable rõ. Một nhóm không thể vừa tự đề xuất, tự sửa, tự duyệt và tự xác nhận kiểm soát nếu chính sách yêu cầu phân tách.

### 6.3. Change Advisory Board và emergency path

Có thể dùng hai đường:
- **Standard release path:** họp/duyệt theo lịch, đủ thời gian impact assessment, PoC, regression, tài liệu và truyền thông.
- **Emergency change path:** áp dụng khi có rủi ro tức thời; có người phê duyệt khẩn được ủy quyền, phạm vi tối thiểu, kế hoạch containment, kiểm tra sau triển khai và hậu kiểm tại phiên họp gần nhất.

Emergency không có nghĩa “bỏ governance”. Nó rút ngắn thời gian ra quyết định và kiểm thử trong giới hạn an toàn đã được tổ chức quy định, đồng thời bắt buộc lưu bằng chứng và hoàn tất hậu kiểm.

## 7. Đánh giá ảnh hưởng trước khi quyết định áp dụng

### 7.1. Sáu câu hỏi impact assessment

1. **Business/process:** quy trình, trạng thái, vai trò, biểu mẫu, approval và các giao dịch đang mở nào thay đổi?
2. **Data/accounting:** có đổi schema, field, master data, mapping, CoA, số dư, journal hoặc report không?
3. **Integration:** API/event/payload, version, retry, idempotency, batch, middleware và hệ thống vệ tinh có bị ảnh hưởng không?
4. **Security/control:** quyền, SoD, audit, dữ liệu cá nhân/tài chính và quyền override có thay đổi không?
5. **Upgrade/compatibility:** có tương thích với ERP build, extension, localization và các phiên bản đang chạy không?
6. **Operations/deployment:** downtime, lịch đóng kỳ, ca trực, support, rollback/forward-fix, đào tạo và hypercare cần gì?

### 7.2. Ma trận đơn vị bị ảnh hưởng

Không chỉ hỏi “đơn vị nào yêu cầu thay đổi?” mà phải hỏi “đơn vị nào sẽ bị ảnh hưởng?”:

| Phạm vi | Câu hỏi |
|---|---|
| Entity đã production | Có giao dịch đang mở, dữ liệu lịch sử, kỳ kế toán, user training hoặc SLA nào bị ảnh hưởng? |
| Entity đang SIT/UAT | Test script, expected result, data fixture và biên bản UAT có phải làm lại không? |
| Entity sắp cutover | Migration, freeze, checklist, tài liệu đào tạo, manifest và kế hoạch go/no-go có đổi không? |
| Entity đang design | Có thể đưa vào template mới trước khi baseline được ký không? |
| Đơn vị khác không trực tiếp tham gia | Có dùng chung CoA, API, master data, report hoặc extension không? |
| Tập đoàn/hợp nhất | KPI, báo cáo group, giao dịch liên công ty và data lineage có thay đổi không? |

### 7.3. Xác định blast radius

Một thay đổi có phạm vi lớn khi nó chạm tới:
- Quy trình được dùng ở nhiều entity hoặc nhiều module.
- Đối tượng dữ liệu chung, schema, ID, trạng thái hoặc quy tắc hạch toán.
- Interface được nhiều site sử dụng.
- Quyền, SoD, approval và audit.
- Báo cáo group, data warehouse hoặc KPI dùng chung.
- Quy trình đóng kỳ, cutover hoặc giao dịch đang mở.

Khi blast radius lớn, không được chỉ test tại entity yêu cầu. Cần chọn representative entities và chạy global regression/cross-entity test.

## 8. Quyết định áp dụng: global, local hay tạm thời

### 8.1. Cây quyết định tham khảo

**Bước 1:** Thay đổi có sửa lỗi hoặc khôi phục kiểm soát đã được baseline yêu cầu không?
- Có: phân loại defect/security fix; xác định severity và release path.
- Không: sang bước 2.

**Bước 2:** Có yêu cầu bắt buộc hoặc nhu cầu địa phương đã được xác minh không?
- Có, chỉ áp dụng một phạm vi: localization package.
- Có, áp dụng nhiều đơn vị: đánh giá đưa vào global template.
- Chưa rõ: Pending validation.

**Bước 3:** Có thể dùng cấu hình được hỗ trợ mà không phá nguyên tắc chung không?
- Có: configuration change có version và test.
- Không: đánh giá extension/integration hoặc thay đổi quy trình.

**Bước 4:** Có phải giữ khác biệt chỉ trong giai đoạn chuyển tiếp không?
- Có: temporary exception với expiry, control bù và owner.
- Không: xử lý như change request chính thức.

**Bước 5:** Thay đổi có tương thích với các đơn vị đang chạy và đơn vị sắp go-live không?
- Có: lên release plan theo từng manifest.
- Không: cần migration/compatibility bridge hoặc trì hoãn wave; không phát hành một phần không kiểm soát.

### 8.2. Ma trận lựa chọn phương án

| Phương án | Khi phù hợp | Rủi ro cần quản lý |
|---|---|---|
| **Áp dụng global patch cho tất cả** | Lỗi chung, phạm vi nhỏ, tương thích ngược và có thể triển khai an toàn | Test đủ các entity, thời gian phát hành, hỗ trợ sau patch |
| **Đưa vào minor/major template release** | Cải tiến quy trình hoặc dữ liệu chung, cần thay đổi test/training và kế hoạch wave | Quản lý version cũ/mới, migration và thời điểm chuyển |
| **Localization package riêng** | Có căn cứ địa phương, không nên ép các entity khác nhận thay đổi | Version package, test local và regression global |
| **Entity configuration riêng** | Khác biệt nằm trong tham số đã được cho phép | Tránh drift, kiểm tra quyền và tính nhất quán báo cáo |
| **Temporary exception** | Phụ thuộc hệ thống cũ hoặc chưa thể chuyển ngay | Expiry, control bù, chi phí duy trì và sunset |
| **Hoãn thay đổi** | Chưa có bằng chứng, rủi ro lớn, thiếu môi trường/test hoặc sắp vào freeze window | Ghi lý do, mitigation, owner và thời điểm xem lại |

## 9. Quản lý đồng thời nhiều version: forward-port, backport và compatibility

### 9.1. Forward-port

**Forward-port** là đưa một sửa lỗi/cải tiến đã được phát hành ở nhánh/version cũ lên baseline hoặc release mới hơn để các đơn vị sắp triển khai nhận được thay đổi đó. Ví dụ A nhận patch v2.3.1; B chưa go-live và dự kiến dùng v2.4.0, vì vậy fix phải được kiểm tra/đưa vào v2.4.0 nếu vẫn có liên quan.

Không sao chép mã/cấu hình một cách máy móc. Cần xác minh hành vi trong version mới, vì logic chuẩn có thể đã được thay đổi hoặc lỗi không còn tái hiện.

### 9.2. Backport

**Backport** là đưa một sửa lỗi từ baseline mới về phiên bản cũ đang được đơn vị production sử dụng, khi việc nâng toàn bộ template chưa khả thi hoặc có rủi ro lớn. Ví dụ C đã phát hiện một lỗi bảo mật trong v2.4.0, nhưng A đang chạy v2.3.1 và chưa thể nâng minor release trong kỳ đóng sổ.

Backport cần:
- Kiểm tra lỗi có tồn tại ở nhánh cũ.
- Xác nhận bản sửa tương thích với API/schema cũ.
- Giữ phạm vi patch nhỏ, có release note và test riêng.
- Kiểm tra không làm thay đổi hành vi ngoài mục tiêu.
- Ghi version nguồn, version đích và lý do duy trì nhánh cũ.

Không backport mọi tính năng mới về mọi phiên bản. Điều đó tạo nhiều nhánh phải duy trì và tăng chi phí regression.

### 9.3. Compatibility matrix

| Thành phần | Template v2.3 | Template v2.4 | Điều kiện tương thích |
|---|---|---|---|
| ERP build 2026.2 | Supported | Supported | Theo ma trận vendor được xác nhận |
| Interface WMS v3.0 | Supported | Requires adapter test | Payload trạng thái mới cần contract test |
| Local package A-v1.2 | Supported | Pending validation | Test các rule và report phụ thuộc |
| Extension approval v1.4 | Supported with patch | Supported v1.5 only | API hook đã đổi contract |
| Migration mapping M-v1.4 | Chỉ cho v2.3 | M-v2.0 cho v2.4 | Không dùng script cũ trên schema mới |
| Regression suite R2.3 | Baseline | Needs update | Test mới cho approval rule và report |

Các trạng thái như Supported, Pending, Deprecated hoặc Not supported phải có bằng chứng và người xác nhận. Không đưa tổ hợp chưa kiểm chứng vào production chỉ vì từng thành phần riêng lẻ đã hoạt động ở nơi khác.

### 9.4. Chính sách thời gian hỗ trợ phiên bản cũ

Tập đoàn nên quy định:
- Phiên bản nào còn được hỗ trợ đầy đủ.
- Thời gian tối đa một entity được ở lại version cũ.
- Có được phép duy trì nhánh patch security riêng không.
- Khi nào phải nâng cấp vì security, compliance, vendor support hoặc compatibility.
- Chi phí hỗ trợ version cũ do đơn vị nào chịu.
- Điều kiện ngừng hỗ trợ và kế hoạch chuyển đổi.

Không giả định vendor hỗ trợ vô thời hạn nhiều phiên bản. Thời gian và điều kiện phải lấy từ hợp đồng/chính sách hỗ trợ thực tế.

## 10. Quy trình quản lý thay đổi và phát hành template

### 10.1. Luồng chuẩn từ yêu cầu đến release

1. **Đăng ký:** tạo Change ID, mô tả vấn đề, nguồn yêu cầu, đơn vị, phiên bản và mức độ khẩn.
2. **Phân loại:** bug, emergency, global enhancement, localization, entity configuration hay temporary exception.
3. **Xác minh:** tái hiện, đối chiếu baseline/policy, thu thập log, dữ liệu và người xác nhận.
4. **Impact assessment:** phân tích quy trình, dữ liệu, tích hợp, quyền, báo cáo, version, vận hành và các entity bị ảnh hưởng.
5. **Chọn phương án:** standard/configuration/extension/localization/backport/forward-port/hoãn; so sánh TCO và rủi ro.
6. **Phê duyệt:** đúng cấp; ghi điều kiện, budget, owner, version đích và entity áp dụng.
7. **Build/config:** tạo artifact có version, review, source control và môi trường triển khai.
8. **Test:** unit, contract, regression, SIT, UAT, security, performance và migration tùy phạm vi.
9. **Release readiness:** xác nhận tài liệu, manifest, support, lịch freeze, backup/rollback hoặc forward-fix.
10. **Deploy theo entity/wave:** theo thứ tự được phê duyệt, ghi version thực tế và kết quả sau triển khai.
11. **Hypercare/monitor:** theo dõi lỗi, queue, dữ liệu, báo cáo và phản hồi người dùng.
12. **Close:** cập nhật baseline, release note, compatibility matrix, knowledge base và lessons learned.

### 10.2. Change request tối thiểu

| Trường | Nội dung |
|---|---|
| Change ID/title | Mã và tên thay đổi duy nhất |
| Requester/entity | Đơn vị đề xuất, người chịu trách nhiệm |
| Current version | ERP, global template, localization, interface và extension đang áp dụng |
| Desired behavior | Hành vi hiện tại, hành vi mong muốn, trigger và ngoại lệ |
| Classification/severity | Bug, enhancement, emergency, local, temporary; mức ảnh hưởng |
| Evidence | Test, log, ảnh, giao dịch mẫu, policy và baseline liên quan |
| Impacted entities | Production, UAT, cutover, design và các hệ thống vệ tinh |
| Proposed target version | Patch/minor/major/local package/configuration |
| Data/integration impact | Schema, mapping, API, ID, queue, GL, report và migration |
| Security/control impact | Role, SoD, audit, quyền override, dữ liệu nhạy cảm |
| Test and release plan | Test case, expected result, environment, schedule, rollback |
| Cost/schedule | Estimate, budget, dependency và downtime |
| Approval/decision | Người phê duyệt, điều kiện, ngày và lý do |
| Deployment manifest | Entity, version trước/sau, ngày áp dụng và người xác nhận |

### 10.3. Release note không chỉ ghi “đã sửa lỗi”

Một release note có ích phải trả lời:
- Vấn đề/giá trị thay đổi là gì?
- Phiên bản nguồn và phiên bản đích?
- Hành vi nào thay đổi và ai bị ảnh hưởng?
- Cấu hình/migration nào cần chạy?
- API/interface có thay đổi contract không?
- Test nào đã chạy, còn giới hạn nào?
- Có cần đào tạo, cập nhật SOP hoặc thông báo người dùng không?
- Cách rollback/forward-fix và đầu mối hỗ trợ?

## 11. Quản lý dữ liệu và migration giữa các phiên bản

Thay đổi template có thể ảnh hưởng dữ liệu đã phát sinh tại đơn vị production hoặc dữ liệu đang được chuẩn bị cho wave mới.

### 11.1. Các dạng thay đổi dữ liệu

| Loại thay đổi | Ví dụ | Việc cần làm |
|---|---|---|
| Thêm field tùy chọn | Thêm mã lý do duyệt lại | Xác định default, null, nguồn nhập, API và report |
| Field bắt buộc mới | Bắt buộc cost center trên đơn mua | Làm sạch giao dịch mở/lịch sử, xác định default hợp lệ và quy trình nhập bổ sung |
| Đổi enum/status | Thêm trạng thái Pending Reapproval | Mapping trạng thái cũ–mới, test workflow và report |
| Đổi khóa/ID | Chuẩn hóa mã pháp nhân hoặc mã chứng từ | Mapping, uniqueness, liên kết lịch sử và interface |
| Đổi quan hệ dữ liệu | Một đơn có nhiều lần duyệt | Migration lịch sử, audit và truy vấn báo cáo |
| Đổi logic tính | Cách xác định ngưỡng hoặc tổng giá trị | Tính lại dữ liệu khi cần, đối soát trước/sau và phê duyệt |
| Đổi CoA/report mapping | Thêm nhóm tài khoản hoặc chiều | Kiểm tra journal, số dư, báo cáo kỳ cũ và kỳ mới |

### 11.2. Nguyên tắc expand–migrate–contract

Với thay đổi schema hoặc interface có nguy cơ phá tương thích, có thể áp dụng mẫu ba bước nếu nền tảng cho phép:

1. **Expand:** thêm trường/API/enum mới theo cách version cũ vẫn hoạt động; chưa xóa trường cũ.
2. **Migrate:** chuyển dữ liệu, cập nhật consumer theo từng đơn vị, chạy dual-read/dual-write chỉ khi kiến trúc và kiểm soát cho phép; đối soát số liệu.
3. **Contract:** sau khi mọi consumer đã chuyển và có sign-off, mới loại bỏ thành phần cũ trong một release riêng.

Đây là mẫu kiến trúc tổng quát, không phải thao tác bắt buộc hoặc khả thi trên mọi sản phẩm ERP. Với SaaS, khách hàng có thể không kiểm soát schema; phải làm theo API/versioning và migration tool chính thức.

### 11.3. Giao dịch đang mở và trạng thái trung gian

Không chỉ dữ liệu master cần quan tâm. Ví dụ, khi đổi workflow duyệt mua:
- Đơn đã tạo nhưng chưa gửi duyệt đang ở trạng thái nào?
- Đơn đã duyệt nhưng chưa nhận hàng có giữ phê duyệt cũ không?
- Đơn đang nhận một phần có phải chạy lại kiểm soát không?
- Đơn đã post AP/GL có bị ảnh hưởng không?
- Giao dịch đang nằm trong queue tích hợp khi deploy thì xử lý theo version nào?
- Báo cáo kỳ đã phát hành có bị thay đổi hồi tố không?

Phải quy định giao dịch nào **tiếp tục theo rule cũ**, giao dịch nào **chuyển sang rule mới**, và giao dịch nào phải được xem xét thủ công. Không tự động tái duyệt hoặc sửa mọi chứng từ lịch sử nếu chưa đánh giá ảnh hưởng tài chính, kiểm soát và audit.

### 11.4. Đối soát trước/sau migration

Tối thiểu kiểm tra:
- Record count theo trạng thái, pháp nhân, kỳ và loại chứng từ.
- Tổng giá trị/tiền tệ và số lượng theo sổ phụ, kho, AR/AP/GL nếu liên quan.
- ID liên kết giữa chứng từ nguồn và chứng từ đích.
- Các trạng thái hold/blocked/approved/pending và người phê duyệt.
- API event đang chờ, đã gửi, retry và dead-letter.
- Báo cáo trước/sau cùng định nghĩa, hoặc ghi rõ thay đổi định nghĩa.
- Các lỗi bị loại khỏi migration có owner, lý do và quyết định.

## 12. Regression test theo phạm vi ảnh hưởng

### 12.1. Phân tầng regression

| Tầng | Mục đích | Ví dụ |
|---|---|---|
| Smoke | Kiểm tra hệ thống và chức năng cơ bản sau deploy | Login, mở phân hệ, tạo chứng từ mẫu |
| Component/unit | Logic rule, validation, mapping riêng | Đổi giá sau duyệt phải chuyển Pending Reapproval |
| Contract/API | Tương thích payload, version và error handling | WMS gửi đơn theo schema cũ và mới |
| Process E2E | Quy trình liên phòng ban | P2P từ đề nghị → duyệt → PO → nhận → AP → GL |
| Cross-entity | Giao dịch và báo cáo giữa các pháp nhân | Liên công ty, group reporting, quyền truy cập |
| Security/SoD | Quyền và audit | Người lập không tự duyệt; user A không xem entity B |
| Data/migration | Dữ liệu lịch sử và giao dịch mở | Mapping trạng thái, record count, số dư |
| Performance | Tải và thời gian phản hồi | Batch posting, đóng kỳ, API throughput |
| Operational | Giám sát, phục hồi và hỗ trợ | Retry queue, alert, runbook, restore |
| Upgrade compatibility | Tương thích các version package | ERP build + template + localization + extension |

### 12.2. Ma trận test theo trạng thái đơn vị

| Loại kiểm thử | Entity đã production | Entity đang UAT | Entity chuẩn bị design |
|---|---|---|---|
| Regression nghiệp vụ | Bắt buộc theo phạm vi ảnh hưởng trước/sau patch | Cập nhật script và chạy lại case liên quan | Đưa rule đã duyệt vào blueprint |
| UAT | Chỉ cần nếu hành vi người dùng hoặc control thay đổi đáng kể | Cập nhật expected result và sign-off lại nếu thay đổi | Lập UAT case cho baseline mới |
| Migration | Kiểm tra giao dịch mở/lịch sử nếu schema hoặc mapping đổi | Re-run mock migration nếu package thay đổi | Cập nhật mapping từ đầu |
| Integration | Contract test với consumer đang chạy | SIT với version mới | Chốt interface contract |
| Training/SOP | Thông báo/đào tạo bổ sung nếu ảnh hưởng thao tác | Cập nhật training trước UAT cuối | Dùng tài liệu phiên bản mới |
| Cutover | Có thể cần downtime hoặc chuyển đổi trạng thái | Cập nhật runbook và checklist | Dùng baseline đã phê duyệt |

Không bắt mọi đơn vị chạy lại toàn bộ test suite cho mọi patch nhỏ; nhưng cũng không rút gọn regression chỉ dựa trên số dòng mã. Scope test phải được giải thích bằng dependency map và rủi ro.

### 12.3. Negative test và test kiểm soát

Nếu thay đổi liên quan phê duyệt, tồn kho, chất lượng hoặc tài chính, cần thử cả:
- User không có quyền.
- Người tạo tự duyệt.
- API/batch bypass UI.
- Gửi event trùng hoặc đến sai thứ tự.
- Timeout giữa hai hệ thống.
- Chứng từ đã post hoặc kỳ đã khóa.
- Giao dịch sửa/hủy/hoàn sau khi đã duyệt.
- User thuộc pháp nhân khác.
- Dữ liệu cũ thiếu field mới.
- Báo cáo chạy lại sau migration.

## 13. Lịch release, freeze window và chiến lược rollout

### 13.1. Release train và thời điểm đóng băng

Có thể tổ chức:
- **Regular release train:** theo lịch tháng/quý đã thống nhất, gom cải tiến và patch không khẩn.
- **Security/critical patch window:** theo mức độ sự cố và chính sách an toàn.
- **Entity rollout window:** gắn với cutover và lịch vận hành của từng đơn vị.
- **Blackout/freeze window:** kỳ đóng sổ, mùa cao điểm, kiểm kê hoặc thời gian hạn chế thay đổi.

Không có một tần suất release phù hợp cho mọi ERP. Cần dựa vào vendor release cadence, năng lực test, hợp đồng support và lịch vận hành thực tế.

### 13.2. Ví dụ lịch cho A, B, C

Giả định:
- A đã production trên v2.3.1.
- B UAT trên v2.3.0, dự kiến go-live sau 6 tuần.
- C đang design và có thể sử dụng v2.4.0 nếu baseline được duyệt.
- Một thay đổi workflow duyệt lại được xác định là enhancement, chưa phải emergency defect.

| Tuần | Entity A | Entity B | Entity C / Global |
|---|---|---|---|
| W0 | Đăng ký yêu cầu, xác nhận hiện trạng và mức ảnh hưởng | Tiếp tục UAT v2.3.0 theo baseline đã ký | Global owner phân loại và mở impact assessment |
| W1 | PoC cấu hình/extension trong sandbox | Đánh giá test case có bị ảnh hưởng; chưa thay baseline tự động | Design authority quyết định phạm vi global hay local |
| W2 | UAT bổ sung và kiểm thử kiểm soát | Nếu thay đổi được duyệt cho B, cập nhật test/manifest; nếu không, giữ baseline và điều kiện chuyển tiếp | Chốt target v2.4.0 hoặc local package, release note draft |
| W3 | Deploy pilot/patch nếu readiness đạt | Regression, SIT/UAT retest và mock cutover theo version được chọn | Phê duyệt compatibility matrix và regression |
| W4 | Hypercare, theo dõi giao dịch và phản hồi | Đóng defect, sign-off và rehearsal cutover | Quyết định release candidate |
| W5 | Xác nhận ổn định; lên lịch nâng tiếp nếu cần | Freeze, cutover readiness và go/no-go | C phát triển trên baseline đã phê duyệt |
| W6 | Tiếp tục production theo manifest | Go-live nếu đủ điều kiện; hypercare | C tiếp tục design/PoC, không lấy nhầm package chưa release |

Đây là lịch minh họa, không phải khuyến nghị luôn deploy A trước rồi mới B. Nếu thay đổi là lỗi kiểm soát bắt buộc, A có thể cần emergency fix; B có thể phải dừng go-live hoặc nhận patch đã kiểm chứng. Nếu chỉ là cải tiến không bắt buộc, B có thể giữ baseline đã UAT và nhận thay đổi ở release kế tiếp theo quyết định được phê duyệt.

### 13.3. Khi nào nên giữ B trên version cũ?

Có thể giữ B trên v2.3.0 khi:
- B đã hoàn thành UAT theo baseline và thay đổi không phải gate.
- Nâng version ngay sẽ làm mất cửa sổ test, migration hoặc cutover an toàn.
- Có bằng chứng version cũ vẫn đáp ứng yêu cầu bắt buộc và được vendor hỗ trợ.
- Có ngày nâng sau go-live, owner, chi phí và kế hoạch regression rõ.

Không giữ version cũ nếu nó có lỗ hổng bảo mật, vi phạm kiểm soát, lỗi dữ liệu trọng yếu hoặc không còn được hỗ trợ theo điều kiện bắt buộc. Khi đó phải xử lý readiness và lịch go-live tương ứng.

## 14. Kiểm soát thay đổi khẩn cấp cho đơn vị production

### 14.1. Containment trước, sửa bền vững sau

Khi A phát hiện lỗi có thể gây sai thanh toán hoặc bypass SoD:
1. Xác định giao dịch, người dùng, đơn vị và khoảng thời gian bị ảnh hưởng.
2. Thực hiện biện pháp containment được phê duyệt: tạm dừng chức năng, giới hạn role, thêm bước kiểm tra độc lập hoặc chặn tích hợp.
3. Bảo toàn log, dữ liệu và chứng từ; không xóa hoặc sửa lịch sử để làm sạch báo cáo.
4. Mở incident/defect với severity và người chỉ huy xử lý.
5. Đánh giá có cần thông báo các đơn vị khác, tài chính, bảo mật hoặc lãnh đạo không.
6. Tạo hotfix/patch trong phạm vi tối thiểu và test theo emergency procedure.
7. Triển khai theo change window khẩn đã được cho phép.
8. Theo dõi giao dịch sau fix, đối soát dữ liệu và kiểm tra không phát sinh lỗi phụ.
9. Hậu kiểm, hoàn tất change record, update release note và đánh giá backport/forward-port.

Containment có thể là biện pháp tạm thời; phải có thời hạn và tiêu chí tháo bỏ. Ví dụ tạm chặn một quyền có thể ảnh hưởng năng suất, nên cần owner và kênh xử lý ngoại lệ hợp lệ.

### 14.2. Hotfix không được tạo nhánh bí mật

Mỗi hotfix cần:
- Version/patch ID riêng.
- Source/configuration artifact được lưu.
- Test evidence và approver.
- Entity/environment đã triển khai.
- Release note và thời điểm áp dụng.
- Kế hoạch đưa fix vào nhánh/template kế tiếp.
- Kế hoạch retire patch nếu nó được thay bằng bản release chính thức.

Không để một sửa đổi chỉ tồn tại trên production của A mà không được quản lý source/config. Nếu B cần chức năng tương tự, phải kiểm tra forward-port; không chép tay từ A.

## 15. Configuration drift và kiểm tra hiện trạng sau release

### 15.1. Nguồn gây drift

- Admin sửa trực tiếp production để xử lý yêu cầu gấp.
- Cấu hình được copy từ một entity nhưng thiếu package/version.
- Vendor patch tự thay tham số hoặc object.
- Một localization được áp dụng nhầm vào entity khác.
- Release pipeline bỏ qua bước kiểm tra hoặc chạy không đủ package.
- Role, workflow, mapping được chỉnh nhưng không tạo change record.
- Tài liệu và manifest không được cập nhật sau deploy.

### 15.2. Cách kiểm soát

1. Chỉ định baseline/version làm nguồn chuẩn.
2. Xác định danh mục tham số được phép khác theo entity/site.
3. Lưu configuration snapshot/export và checksum nếu sản phẩm hỗ trợ.
4. So sánh cấu hình thực tế với manifest và package đã duyệt theo lịch.
5. Phân loại drift: approved variance, expired exception, unauthorized change, vendor-managed change.
6. Tạo remediation ticket, owner, hạn và rủi ro.
7. Đưa các thay đổi hợp lệ vào package/version tiếp theo; loại bỏ hoặc hợp thức hóa ngoại lệ theo đúng thẩm quyền.
8. Định kỳ kiểm tra quyền admin và audit log.

Một bản cấu hình production khác baseline chưa chắc sai nếu có exception hợp lệ; nhưng nếu không có ID, thời hạn và owner, không thể chứng minh khác biệt đó đang được kiểm soát.

## 16. Quản lý tài liệu, đào tạo và vận hành theo phiên bản

### 16.1. Tài liệu phải cùng version với hệ thống

| Tài liệu | Thông tin version cần ghi |
|---|---|
| Process blueprint/SOP | Global template version, localization và entity áp dụng |
| User guide/training | Màn hình, trạng thái, role và quy trình của release tương ứng |
| Configuration catalog | Package version, tham số, owner, giá trị và ngày hiệu lực |
| Interface specification | API contract, schema version, endpoint/environment |
| Migration mapping | Mapping version, source snapshot, target template |
| Test suite | Test case version, expected result và environment |
| Runbook/support | Release, lỗi đã biết, queue, monitoring, rollback và escalation |
| Report dictionary | KPI definition version, source, filter, cut-off và mapping |

Không phát một hướng dẫn dùng chung nếu các đơn vị đang dùng workflow khác nhau mà không ghi phạm vi áp dụng. Tài liệu sai version có thể khiến người dùng thao tác theo trạng thái không còn tồn tại hoặc đội support chẩn đoán nhầm lỗi.

### 16.2. Đào tạo theo mức thay đổi

- **No user impact:** thông báo release note và cập nhật tài liệu quản trị.
- **Minor process impact:** hướng dẫn key user, quick reference và thông báo người dùng bị ảnh hưởng.
- **Role/control change:** đào tạo lại nhóm có quyền, thực hiện test xác nhận hiểu biết và cập nhật approval matrix.
- **Major process change:** đào tạo theo vai trò, cập nhật SOP, UAT lại, đánh giá readiness và hỗ trợ tại chỗ.

Mỗi đơn vị cần lưu danh sách đối tượng, nội dung, version đào tạo, ngày hoàn thành và người xác nhận khi thay đổi ảnh hưởng đến kiểm soát.

## 17. Bài tập thực hành và hướng dẫn tự đối chiếu

### 17.1. Đề bài

Một chương trình ERP có ba đơn vị:
- **A** production trên Global Template v1.8.2.
- **B** đang UAT trên v1.8.1, dự kiến go-live sau 4 tuần.
- **C** chưa bắt đầu build, dự kiến dùng baseline tiếp theo.

A phát hiện lỗi: khi thay đổi cost center trên đơn mua đã được duyệt nhưng chưa nhận hàng, workflow không yêu cầu duyệt lại. Policy đã ký quy định thay đổi cost center phải được duyệt lại. Đội dự án xác nhận lỗi có thể tái hiện ở A và một tenant UAT khác. Thay đổi dự kiến cần:
- Sửa rule workflow.
- Thêm trạng thái Pending Reapproval.
- Cập nhật API event gửi sang WMS.
- Cập nhật báo cáo đơn mua chờ duyệt.
- Bổ sung 6 testcase regression.

B đang chạy 20 testcase UAT, trong đó 4 testcase kiểm tra sửa đơn mua và đồng bộ WMS. B chưa hoàn tất mock cutover. A đang có 35 đơn mua đã duyệt nhưng chưa nhận hàng; 8 đơn trong số đó đã được gửi sang WMS nhưng chưa xác nhận nhận hàng.

**Yêu cầu:**
1. Phân loại đây là defect, enhancement hay localization; lý do?
2. Liệt kê các thành phần/version và entity bị ảnh hưởng.
3. Đề xuất đường xử lý cho A, B và C.
4. Nêu cách xử lý 35 đơn đang mở của A, đặc biệt 8 đơn đã gửi WMS.
5. Đề xuất regression/UAT và điều kiện release.
6. Viết các mục chính của change record và deployment manifest sau release.

### 17.2. Gợi ý tự đối chiếu

**1. Phân loại:** đây là **defect/control failure** vì policy và baseline đã ký yêu cầu duyệt lại khi cost center thay đổi, nhưng hệ thống không thực thi. Việc lỗi tái hiện ở nhiều tenant cho thấy không nên coi là nhu cầu riêng của A. Mức severity cần đánh giá theo tác động thực tế, giao dịch đã xử lý và khả năng vi phạm kiểm soát.

**2. Thành phần bị ảnh hưởng:**
- Global workflow rule và trạng thái Pending Reapproval.
- API event/contract gửi WMS, consumer mapping và retry.
- Report dictionary/report query của đơn mua chờ duyệt.
- Role/SoD, approval audit và thông báo người duyệt.
- Test suite: 6 testcase regression mới và 4 UAT case của B cần cập nhật.
- Open transactions của A, đặc biệt 35 đơn và 8 đơn đang chờ phản hồi WMS.
- SOP, user guide, support runbook, deployment manifest và compatibility matrix.

**3. Đường xử lý:**
- **A:** containment nếu cần theo đánh giá rủi ro; hotfix/patch sau emergency hoặc corrective change approval; chạy regression, đối soát đơn mở và hypercare.
- **B:** vì lỗi liên quan policy bắt buộc, không được go-live với trạng thái chưa kiểm soát. Cập nhật baseline/test version, retest 4 UAT case liên quan và các case phụ thuộc; nếu không đủ thời gian, điều chỉnh go-live/readiness theo quyết định có thẩm quyền.
- **C:** đưa fix vào baseline kế tiếp, forward-port và dùng release đã được phê duyệt; không tiếp tục build trên baseline biết có defect kiểm soát.

**4. Xử lý giao dịch mở:**
- Lập danh sách 35 đơn với ID, cost center trước/sau, trạng thái duyệt, trạng thái nhận hàng, event ID và người sở hữu.
- Với 27 đơn chưa gửi WMS: xác định có phải chuyển sang Pending Reapproval; người có quyền duyệt lại theo workflow mới.
- Với 8 đơn đã gửi WMS: không gửi lại mù quáng. Đối chiếu event ID và trạng thái ở ERP/WMS; xác định WMS đã nhận, đã pick/nhận một phần hay chưa xử lý. Nếu cần cập nhật, dùng event version/compensating message được thiết kế, idempotency và reconciliation; không tạo PO hoặc lệnh kho trùng.
- Ghi nhận quyết định cho từng trạng thái, giữ audit và đối soát trước/sau.

**5. Test và release:**
- Unit test rule cost center.
- Negative test người lập tự duyệt, người không có quyền duyệt, API bypass UI.
- Contract test WMS với schema/event cũ và mới.
- E2E: sửa đơn → Pending Reapproval → duyệt lại → WMS nhận cập nhật đúng một lần → nhận hàng → AP/GL nếu thuộc phạm vi.
- Report test cho pending approval và trạng thái lịch sử.
- Regression 6 case mới + 4 case UAT B liên quan + kiểm tra quyền và giao dịch mở.
- Chỉ release khi gate policy đạt, đối soát WMS không có duplicate/lost event, manifest/version và runbook sẵn sàng.

**6. Change record/manifest:** ghi defect ID, policy/baseline tham chiếu, severity, affected entities A/B/C, source/target version, workflow/API/report/data impact, migration/reconciliation plan, test IDs/evidence, approver, deploy time, rollback/forward-fix, hypercare owner. Manifest ghi chính xác package/version thực tế của từng entity sau khi triển khai.

## 18. Chỉ số quản trị version và release

| KPI | Cách đo | Ý nghĩa và giới hạn |
|---|---|---|
| Version currency | Entity đang dùng release còn được hỗ trợ / tổng entity | Không phải đơn vị nào cũng phải cùng version tại một thời điểm |
| Unmanaged drift count | Số thay đổi cấu hình không có change ID hoặc quá hạn | Cần phân biệt với localization đã duyệt |
| Change lead time | Thời gian từ hồ sơ đủ đến release | Đo cùng chất lượng và mức độ rủi ro |
| Regression pass rate | Case đạt / case đã chạy trong phạm vi release | Không tính Not run/Blocked thành Pass |
| Hotfix recurrence | Lỗi tái xuất hiện sau patch hoặc ở entity khác | Đánh giá chất lượng root-cause và forward-port |
| Upgrade effort per entity | Ngày công phân tích/test/triển khai cho mỗi entity | Theo dõi độ phức tạp của nhiều version |
| Cross-entity defect rate | Lỗi do thay đổi một package gây ảnh hưởng đơn vị khác | Cho thấy thiếu regression/compatibility |
| Exception aging | Tuổi các temporary exception còn active | Cảnh báo nợ chuyển tiếp |
| Manifest completeness | Entity có manifest đầy đủ version và ngày deploy / tổng entity | Nếu thiếu, khó tái tạo trạng thái thực tế |
| Release rollback/forward-fix rate | Tỷ lệ release phải phục hồi hoặc sửa tiếp | Đọc cùng mức độ nghiêm trọng, không khuyến khích che giấu lỗi |

KPI không nên tạo động lực phát hành nhanh bằng mọi giá. Một release được trì hoãn vì thiếu bằng chứng cho gate bắt buộc có thể là quyết định quản trị tốt hơn phát hành đúng lịch nhưng tạo rủi ro dữ liệu hoặc kiểm soát.

## 19. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Sửa template đang dùng mà không tạo version mới | Không tái tạo được cấu hình mà A/B đã kiểm thử | Baseline bất biến, phát hành patch/minor/major có manifest |
| Cho rằng mọi entity phải nâng cùng ngày | Tăng rủi ro cutover, thiếu năng lực hỗ trợ | Quản lý version theo entity với compatibility matrix và giới hạn support |
| Cho phép B tiếp tục go-live với lỗi control bắt buộc | Rủi ro vi phạm policy và dữ liệu | Phân loại severity/gate, retest và readiness sign-off |
| Chép hotfix của A sang B không kiểm chứng | Có thể không tương thích API/config của B | Forward-port và chạy regression trên target version |
| Backport mọi tính năng mới | Tạo nhiều nhánh và nợ hỗ trợ | Chỉ backport fix cần thiết, có owner và thời hạn |
| Chỉ test màn hình vừa sửa | Bỏ sót WMS, báo cáo, GL, quyền và giao dịch mở | Impact-based regression theo dependency map |
| Không quản lý giao dịch đang mở | Chứng từ cũ mang trạng thái sai hoặc event trùng | Lập open transaction migration/reconciliation plan |
| Dùng một release note cho mọi phiên bản | Người dùng và support hiểu nhầm hành vi | Tài liệu gắn version, entity và phạm vi |
| Để temporary exception không có sunset | Mỗi entity duy trì nhánh riêng vô thời hạn | Expiry, control bù, owner và kế hoạch retire |
| Chỉ dựa vào vendor “compatible” | Không phát hiện package/local config riêng gây lỗi | Test tổ hợp thực tế và lưu evidence |
| Không kiểm tra configuration drift | Production khác baseline mà không ai biết | Snapshot, compare, audit và remediation |
| Không hậu kiểm emergency change | Hotfix tạm trở thành cấu hình vĩnh viễn không quản trị | Post-implementation review, forward-port và close record |

## 20. Checklist trước khi phát hành thay đổi template nhiều đơn vị

- [ ] Baseline/version hiện tại của mọi entity và wave đã được xác định.
- [ ] Thay đổi được phân loại là emergency, defect, global enhancement, localization, entity config hay exception.
- [ ] Có Change ID, owner, lý do, bằng chứng và policy/requirement liên quan.
- [ ] Impact assessment bao phủ quy trình, dữ liệu, tích hợp, quyền, báo cáo, vận hành và version.
- [ ] Compatibility matrix chỉ rõ tổ hợp ERP/template/localization/extension/interface/test được hỗ trợ.
- [ ] Quyết định global/local/temporary đã được đúng cấp phê duyệt.
- [ ] Giao dịch đang mở và event đang chờ được phân loại, có cách xử lý và đối soát.
- [ ] Migration/schema/API change có kế hoạch, version và bằng chứng kiểm thử.
- [ ] Regression gồm UI/API, negative, E2E, cross-entity, security, data và performance theo ảnh hưởng.
- [ ] UAT của đơn vị đang triển khai được cập nhật và sign-off lại nếu expected behavior thay đổi.
- [ ] Manifest, release note, SOP, training, runbook và monitoring được cập nhật đúng version.
- [ ] Freeze window, downtime, backup/rollback hoặc forward-fix và hypercare được xác nhận.
- [ ] Emergency patch có containment, approver, hậu kiểm và kế hoạch backport/forward-port.
- [ ] Mỗi entity có readiness/go-no-go riêng; không suy ra sẵn sàng chỉ vì entity khác đã chạy thành công.
- [ ] Sau release, configuration drift, defect, reconciliation và feedback được theo dõi.

**Ghi nhớ:** Một global template có thể tiến hóa mà không làm mất kiểm soát nếu **phiên bản đã phát hành được giữ bất biến, thay đổi được phân loại và phê duyệt, mỗi entity có manifest riêng, các nhánh cũ/mới có compatibility rõ, giao dịch mở được đối soát và regression chạy theo phạm vi ảnh hưởng**. Khi một đơn vị production cần sửa khác với đơn vị sắp go-live, quyết định đúng phải dựa trên mức độ bắt buộc, rủi ro, bằng chứng và readiness của từng đơn vị; không dựa riêng vào mong muốn triển khai nhanh hoặc giữ mọi nơi giống nhau bằng mọi giá.
