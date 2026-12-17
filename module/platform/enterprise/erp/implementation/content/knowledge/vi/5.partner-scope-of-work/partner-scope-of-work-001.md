# Phân định trách nhiệm khách hàng, nhà cung cấp và bên tích hợp

## 1. Vì sao phân định trách nhiệm là phần cốt lõi của triển khai ERP?

Một dự án ERP liên quan đồng thời tới quy trình nghiệp vụ, phần mềm, hạ tầng, dữ liệu, hệ thống vệ tinh và người sử dụng. Chẳng hạn, để một đơn bán từ CRM được ghi nhận và xuất kho đúng trong ERP, doanh nghiệp phải xác nhận quy tắc đơn hàng; nhà cung cấp ERP phải cung cấp chức năng hoặc API phù hợp; bên tích hợp phải thiết kế luồng truyền, chuyển đổi dữ liệu và xử lý lỗi. Nếu hợp đồng chỉ ghi “kết nối CRM và ERP” mà không ghi người cấp API, người duyệt mapping, người chạy đối soát và người ký nghiệm thu, sự cố sẽ bị đẩy qua lại giữa các bên.

Bài học thuộc dịch vụ **ERP_IMPLEMENTATION**: lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch tới nghiệm thu, hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Chủ đề nằm trong chương **Phạm vi đối tác**, tập trung vào ba vai trò:

- **Khách hàng (K):** doanh nghiệp sử dụng ERP, bao gồm ban chỉ đạo, chủ quy trình, chủ dữ liệu, bộ phận IT, tài chính, bảo mật và các nhóm người dùng.
- **Nhà cung cấp ERP (N):** bên cấp quyền sử dụng sản phẩm, vận hành phần sản phẩm/hạ tầng thuộc hợp đồng, cung cấp API và tài liệu chuẩn, hỗ trợ xử lý lỗi sản phẩm.
- **Bên triển khai/tích hợp (T):** bên khảo sát, thiết kế, cấu hình, tùy chỉnh, xây giao diện, chuyển dữ liệu, điều phối kiểm thử và hỗ trợ go-live theo Statement of Work (SOW).

N và T có thể là cùng một công ty hoặc nhiều đối tác. Vì vậy, **phải phân định theo vai trò và đầu việc, sau đó gắn với pháp nhân trong hợp đồng**, không mặc định hai tên gọi là hai nhà thầu. Trường hợp có nhà cung cấp CRM/WMS thứ tư, cần một cơ chế ràng buộc và phối hợp riêng; hợp đồng giữa K với T không tự động bắt nhà cung cấp thứ tư phải cung cấp API hay hỗ trợ đúng thời hạn.

### Kết quả học tập

Sau bài này, người học có thể lập ma trận RACI có một người chịu trách nhiệm cuối cùng cho mỗi hoạt động; chuyển RACI thành phạm vi SOW đo được; phân định các quyết định liên quan dữ liệu, phân quyền, tích hợp và nghiệm thu; quản lý phụ thuộc, thay đổi, sự cố nhiều bên; và xác định bộ hồ sơ bàn giao ERP đủ để vận hành.

## 2. Bốn lớp trách nhiệm phải phân định riêng

| Lớp | Câu hỏi | Ví dụ khi chuyển dữ liệu |
|---|---|---|
| **Thực hiện** | Ai trực tiếp làm, xây dựng, kiểm thử? | T viết pipeline nạp dữ liệu. |
| **Quyết định nghiệp vụ** | Ai có quyền phê duyệt quy tắc hoặc ngoại lệ? | Chủ dữ liệu K quyết định gộp hai mã khách hàng. |
| **Nghiệm thu** | Bằng chứng nào đủ, ai ký nhận? | K ký đối soát công nợ; T nộp log nạp và báo cáo chênh lệch. |
| **Sửa lỗi và trách nhiệm hợp đồng** | Ai xử lý nguyên nhân, theo thời hạn và chi phí nào? | T sửa script ETL lỗi; N sửa lỗi API chuẩn; K làm sạch dữ liệu nguồn sai. |

Không suy ra rằng ai thao tác hệ thống sẽ tự động có quyền phê duyệt dữ liệu. Việc T nạp được 10.000 bản ghi không chứng minh số dư, mã hàng hoặc quan hệ khách hàng đã đúng. Ngược lại, việc K ký quyết định go-live không có nghĩa K là bên chịu trách nhiệm viết mã hay sửa lỗi sản phẩm.

**RACI là công cụ quản trị phối hợp; SOW và hợp đồng là nơi quy định phạm vi công việc, điều kiện giao hàng, SLA, quyền sở hữu trí tuệ, điều khoản phí và cơ chế xử lý tranh chấp.** Không lấy một bảng RACI chung chung để thay thế các nghĩa vụ đã được ký.

## 3. Sử dụng RACI đúng cách

- **R — Responsible:** bên thực hiện công việc. Một hàng có thể có nhiều R nếu thật sự cùng thực hiện.
- **A — Accountable:** bên chịu trách nhiệm cuối cùng cho một công việc hoặc quyết định xác định rõ. Nên có **đúng một A** trên mỗi hàng.
- **C — Consulted:** bên phải được tham vấn trước khi hoàn tất; giao tiếp hai chiều.
- **I — Informed:** bên được thông báo tiến độ hoặc kết quả; không phải người phê duyệt.

Nếu một hàng có hai A, có thể hàng đó đang gộp hai quyết định. Ví dụ “chuyển dữ liệu thành công” nên tách thành (1) phê duyệt mapping, (2) tạo công cụ và thực hiện nạp, (3) đối soát, (4) phê duyệt số dư. Mỗi việc có một A riêng.

### Ma trận RACI mẫu cho ERP

Ký hiệu cột **K = khách hàng, N = nhà cung cấp ERP, T = bên triển khai/tích hợp**. Ô `A/R` nghĩa là bên đó vừa chịu trách nhiệm cuối cùng vừa trực tiếp thực hiện. Ma trận minh họa giả định **T được thuê triển khai cấu hình và tích hợp, N chịu trách nhiệm sản phẩm ERP chuẩn, K quyết định nghiệp vụ**; khi áp dụng thực tế phải chỉnh theo SOW và gắn A với người/đơn vị cụ thể.

| Hoạt động và sản phẩm bàn giao | K | N | T | Bằng chứng |
|---|:---:|:---:|:---:|---|
| Phê duyệt phạm vi, ngân sách, mục tiêu | A/R | I | C | Project charter, baseline phạm vi |
| Điều phối khảo sát hiện trạng, lập fit-gap register | A | C | R | Workshop log, danh mục gap |
| Chọn dùng quy trình chuẩn hay tùy chỉnh | A/R | C | C | Decision log, đánh giá tác động |
| Cấp license, tenant và chức năng đúng hợp đồng | C | A/R | I | Tenant, license, hợp đồng |
| Cung cấp API chuẩn và tài liệu đúng phiên bản | I | A/R | C | API specification, giới hạn và sandbox |
| Thiết kế cấu hình ERP, workflow và extension | C | C | A/R | Blueprint, thiết kế, cấu hình |
| Duyệt nguyên tắc phân quyền và SoD | A/R | C | R | Ma trận vai trò đã ký |
| Cấu hình và kiểm thử quyền theo thiết kế | C | C | A/R | Bằng chứng test quyền được/cấm |
| Làm sạch master data nguồn | A/R | I | C | Dữ liệu chuẩn hóa và biên bản |
| Phê duyệt mapping dữ liệu nghiệp vụ | A | C | R | Mapping version được duyệt |
| Xây và chạy ETL/migration | C | C | A/R | Log, kết quả chạy thử |
| Ký chấp nhận đối soát số dư, dữ liệu | A/R | C | R | Biên bản đối soát, ngoại lệ |
| Thiết kế và xây giao diện tích hợp | C | C | A/R | Interface spec, code, SIT |
| Sửa lỗi sản phẩm ERP chuẩn đã xác định | I | A/R | C | Ticket sản phẩm và bản sửa |
| Điều phối SIT và quản lý lỗi liên hệ thống | R | C | A/R | Bộ test, defect log, kết quả |
| Thực hiện và ký UAT nghiệp vụ | A/R | C | R | Kịch bản và biên bản UAT |
| Quyết định go/no-go trước cutover | A/R | C | R | Readiness checklist, biên bản |
| Điều phối chạy runbook cutover | C | R | A/R | Nhật ký cutover, smoke test |
| Điều phối phân loại ticket hypercare | R | R | A/R | Ticket log, assignment, SLA |
| Nghiệm thu sản phẩm bàn giao theo SOW | A/R | I | C | Hồ sơ nghiệm thu ký |
| Tiếp nhận quản trị vận hành sau hypercare | A/R | R | R | Runbook, bàn giao và SLA |

Không có nghĩa mọi hàng buộc phải giao T. Nếu N nhận triển khai trực tiếp thì điều chỉnh RACI và SOW tương ứng. Khi có nhiều công ty con hoặc nhà tích hợp, nên đưa các nhóm đó thành cột riêng, tránh gộp những bên có nghĩa vụ hợp đồng khác nhau.

**RACI cấp tổ chức chưa đủ để vận hành:** thay ô K có A bằng vai trò cụ thể như kế toán trưởng, chủ quy trình order-to-cash, chủ dữ liệu vật tư hoặc trưởng vận hành; thay N/T bằng người phụ trách phần sản phẩm/giao diện. Ghi người thay thế và thẩm quyền ủy quyền. Người ký nghiệm thu dịch vụ theo hợp đồng có thể khác với A phụ trách triển khai kỹ thuật — phải ghi thành hai hoạt động.

## 4. Biến RACI thành gói công việc trong SOW

**SOW (Statement of Work)** là mô tả công việc, sản phẩm bàn giao và tiêu chí hoàn thành thuộc hợp đồng/phụ lục. Mỗi gói SOW nên chỉ rõ:

| Trường cần có | Nội dung |
|---|---|
| Mã và mục tiêu | Mã duy nhất, kết quả nghiệp vụ cần đạt, hệ thống liên quan |
| Phạm vi bao gồm | Module, quy trình, pháp nhân, địa điểm, chiều dữ liệu, phiên bản, môi trường |
| Ngoài phạm vi | Những luồng/chức năng không được tính trong phí, kể cả dữ liệu lịch sử |
| Deliverables | Blueprint, cấu hình, mã và tài liệu theo thỏa thuận, mapping, test evidence, runbook |
| Điều kiện đầu vào | API, dữ liệu, người phê duyệt, sandbox, tài khoản, quyền, thời điểm phải bàn giao |
| Phân công | RACI theo vai trò, đầu mối từng bên, phụ thuộc bên thứ tư nếu có |
| Tiêu chí nghiệm thu | Test case, kiểm tra đối soát, hiệu năng, giới hạn lỗi, người ký và cách xử lý ngoại lệ |
| Tiến độ | Mốc thiết kế, SIT, UAT, cutover, hypercare, bàn giao |
| Giá và thay đổi | Fixed price/ngày công, giả định, số vòng sửa, trường hợp phải CR, mốc thanh toán |
| Vận hành và rủi ro | SLA, bảo mật, bảo hành, escalation, giới hạn trách nhiệm theo hợp đồng |

Tên “kết nối ERP với CRM” không phải phạm vi đủ rõ: cần phân biệt nhận đơn bán, đồng bộ khách hàng, trả trạng thái giao, xử lý hoàn hủy, báo cáo đối soát. Các luồng khác chiều hoặc khác nghiệp vụ có thể là gói riêng với chi phí và tiêu chí riêng.

### Ví dụ trích đoạn SOW cho một giao diện

**Mã:** `INT-SALES-01`. **Mục tiêu:** đơn đã xác nhận trong CRM được tạo một lần tại ERP để kho tiếp nhận và xử lý. Dữ kiện sau là **giả định đào tạo**, không phải điều khoản áp dụng chung.

**In-scope:** một luồng CRM → ERP, mapping header và dòng đơn, mã khách hàng/sản phẩm, xử lý lỗi validation, retry có kiểm soát, chống tạo đơn trùng bằng khóa giao dịch, log và cảnh báo, báo cáo đối soát cuối ngày, SIT, tài liệu vận hành. Sản lượng dự kiến 2.000 đơn/ngày, cần xác minh khi thiết kế.

**Out-of-scope:** trạng thái vận chuyển ERP → CRM, hoàn trả, đồng bộ lịch sử nhiều năm, tái thiết kế bảng giá CRM.

**Phân công:** K cung cấp yêu cầu, dữ liệu thử đã che thông tin nhạy cảm, chủ mapping và đầu mối CRM; N cung cấp API ERP, phiên bản tương thích, quota, cách trả lỗi và sandbox theo hợp đồng; T thiết kế và xây giao diện, thử tình huống lỗi, bàn giao log đối soát, runbook.

**Tiêu chí chấp nhận:** với các kịch bản UAT đã duyệt, đơn hợp lệ được tạo đúng **một lần**, đơn sai dữ liệu bị từ chối có lý do và có quy trình sửa/phát lại; các chênh lệch giữa CRM và ERP được giải thích hoặc phê duyệt ngoại lệ. Ngưỡng tải và thời gian phản hồi phải ghi rõ **điều kiện tải, môi trường thử, cách tính và người ký**, không gán một giá trị chung cho mọi hệ thống.

**Phụ thuộc:** sandbox và API được kiểm tra truy cập trước khi bắt đầu phát triển; mapping được K phê duyệt trước khi hoàn tất SIT. Nếu đối tác CRM không cung cấp API đúng lịch, PM phải ghi nhận ảnh hưởng và xử lý theo quy trình phụ thuộc/thay đổi. Mã nguồn bàn giao không đồng nghĩa hệ thống đã được K nghiệm thu.

## 5. Phân công theo vòng đời dự án ERP

### 5.1. Lựa chọn giải pháp và fit-gap

**K:** xác định mục tiêu, quy trình hiện trạng, kiểm soát bắt buộc, ưu tiên nghiệp vụ; cử người được quyền quyết định khi các phòng ban bất đồng. **N:** giải thích khả năng chuẩn thực có, phiên bản, điều kiện bản quyền, hạn chế API, lộ trình và các cam kết sản phẩm. **T:** tổ chức workshop, lập fit-gap register, so sánh phương án dùng chuẩn/cấu hình/tùy chỉnh, ước lượng tác động đến tích hợp, dữ liệu, UAT, thời gian và chi phí.

Một dòng fit-gap cần có mã yêu cầu, mô tả, phương án, người đề xuất, người quyết định, trạng thái, giả định và liên kết tới SOW/CR. Không coi phát biểu “có thể phát triển” của N là tính năng chuẩn đã sẵn sàng; phải ghi liệu đã có sản phẩm, cần cấu hình hay phải làm mới.

### 5.2. Thiết kế quy trình, cấu hình và phân quyền

K xác nhận ai được tạo/sửa/duyệt/hủy chứng từ, ai quản lý danh mục và số dư; phê duyệt **phân tách nhiệm vụ (Segregation of Duties, SoD)**. T lập ma trận vai trò, cấu hình workflow và thử cả trường hợp người dùng **được phép** lẫn **bị cấm**. N chịu trách nhiệm cung cấp hành vi và giới hạn phân quyền của sản phẩm chuẩn; khi lỗi phát sinh từ chức năng chuẩn, N điều tra theo hợp đồng.

Phải nêu rõ ai có quyền admin tenant, cấp token tích hợp, luân chuyển khóa bí mật, mở/khóa tài khoản, xem log bảo mật và thu hồi quyền khi dự án kết thúc. Không dùng tài khoản chung che mất dấu vết thao tác; quyền kỹ thuật và quyền chấp nhận rủi ro phải nằm đúng người được ủy quyền.

### 5.3. Tích hợp CRM, WMS, ngân hàng, HRM, BI

Trách nhiệm của giao diện nên chia theo **từng công đoạn của thông điệp**:

| Thành phần | Bên sở hữu trách nhiệm thường gặp |
|---|---|
| Ý nghĩa nghiệp vụ, mã khách hàng/mã sản phẩm, rule hạch toán | Chủ quy trình/chủ dữ liệu K |
| ERP API chuẩn, giới hạn quota, schema, xác thực phía ERP | N, theo hợp đồng sản phẩm |
| API của hệ thống vệ tinh do đối tác khác vận hành | Bên sở hữu hệ thống đó; K bảo đảm đầu mối và nghĩa vụ |
| Mapping, transform, queue, retry, giám sát, đối soát | T theo phạm vi SOW; K duyệt rule nghiệp vụ |
| SIT toàn tuyến, kiểm tra thất bại và xử lý lặp | T điều phối, N/K/hệ thống vệ tinh cùng cung cấp bằng chứng |
| Monitoring và phát lại sau go-live | Đội vận hành được K chỉ định và được N/T bàn giao |

Ví dụ CRM gửi 100 đơn, ERP tạo 98. T cần trace theo correlation ID, log từng chặng, phản hồi API, dữ liệu và mã lỗi để phân loại. Có thể 2 đơn thiếu mã khách hàng (K xử lý), API ERP lỗi trái tài liệu (N xử lý) hoặc logic retry gây mất thông điệp (T xử lý). **Đầu mối điều phối sự cố** chịu trách nhiệm theo dõi đến khi đóng, dù người sửa là tổ chức khác.

### 5.4. Di chuyển, làm sạch và đối soát dữ liệu

Migration không đơn thuần là import. Cần quyết định dữ liệu nào chuyển, dữ liệu nào lưu tra cứu, ai làm sạch, ai xây mapping, ai chạy thử, ai đối chiếu số dư và ai chấp nhận sai lệch.

| Hoạt động | Trách nhiệm nghiệp vụ | Trách nhiệm kỹ thuật |
|---|---|---|
| Chọn phạm vi dữ liệu và lịch sử | K phê duyệt và xác định nhu cầu kiểm toán | T tư vấn; N xác nhận giới hạn dữ liệu/ERP |
| Chuẩn hóa mã, khách hàng, nhà cung cấp, đơn vị tính | Chủ dữ liệu K quyết định bản ghi đúng | T hỗ trợ profiling/làm sạch nếu nằm trong SOW |
| Mapping field, mã và quy tắc chuyển | K phê duyệt ý nghĩa nghiệp vụ | T thiết kế mapping; N xác nhận schema/validation |
| Mock migration và delta load | K cung cấp dữ liệu, cửa sổ truy cập | T xây ETL và chạy, N hỗ trợ API/công cụ chuẩn |
| Đối soát số dòng, công nợ, tồn, số dư kế toán | K xác nhận số liệu đúng và ngoại lệ chấp nhận | T nộp log đối soát và sửa lỗi chuyển |
| Trích xuất/xóa tệp tạm, masking dữ liệu thử | K xác định chính sách và quyền | Mỗi bên bảo vệ dữ liệu/môi trường mình kiểm soát |

**Ví dụ:** hệ thống cũ có 5.000 hồ sơ khách hàng, trong đó 200 bản ghi trùng mã số thuế. T có thể báo trùng, đề xuất quy tắc hợp nhất và xây script; **K phải quyết định** hồ sơ nào được hợp nhất vì kết quả có thể ảnh hưởng công nợ, hợp đồng và lịch sử giao dịch. Sau nạp, số dòng đúng không đủ: cần so khớp **số tiền, khóa tham chiếu, đơn vị tính và giao dịch đang mở** theo mức trọng yếu được K phê duyệt.

### 5.5. SIT, UAT, cutover và go/no-go

**Unit test:** nhóm phát triển kiểm tra cấu phần đã xây. **SIT (System Integration Testing):** T thường điều phối thử liên hệ thống, trong đó K và N cung cấp dữ liệu hoặc xử lý lỗi của phần mình. **UAT (User Acceptance Testing):** K bố trí người dùng, xác nhận kịch bản nghiệp vụ, kết quả và kiểm soát nội bộ; T hỗ trợ test, triage và sửa lỗi. Không giao T tự ký UAT thay cho chủ quy trình của K.

Trước go-live, T xây **runbook cutover**: khóa nguồn, trích xuất delta, nạp, đối soát, mở tích hợp, mở quyền người dùng, smoke test và các bước khôi phục nếu khả thi. N nêu điều kiện đối với tenant, API, bảo trì hoặc cập nhật phiên bản; K đánh giá rủi ro tác nghiệp, chấp nhận ngoại lệ và **ra quyết định go/no-go** theo thẩm quyền đã thống nhất. Phải ghi rõ cửa sổ thực hiện và mốc còn có thể rollback; không gọi một phương án là rollback nếu chưa kiểm chứng khả năng quay về dữ liệu/trạng thái hợp lệ.

### 5.6. Hypercare và chuyển giao vận hành

Trong hypercare, nên có **một kênh nhận ticket thống nhất**, nhưng vẫn phân loại nhóm sở hữu lỗi:

- Lỗi sản phẩm chuẩn: N điều tra/sửa theo SLA và điều kiện hỗ trợ đã ký.
- Lỗi mapping, cấu hình hoặc mã tích hợp thuộc SOW: T sửa, test lại và cập nhật runbook.
- Dữ liệu nguồn sai, quy tắc nghiệp vụ chưa được quyết: K xác định hướng xử lý; T/N hỗ trợ khi liên quan kỹ thuật.
- Chức năng mới sau go-live: đánh giá thay đổi phạm vi và chi phí qua CR, không mặc định là sửa lỗi miễn phí.

Đóng ticket cần xác nhận ảnh hưởng nghiệp vụ đã được khắc phục, có bằng chứng retest/đối soát, người chấp nhận, nguyên nhân và biện pháp phòng ngừa nếu phù hợp. Bàn giao vận hành chỉ hoàn tất khi K có tài liệu, quyền truy cập, sơ đồ tích hợp, danh sách lỗi tồn, cơ chế escalation và lịch hỗ trợ còn hiệu lực. SOW cần định nghĩa điều kiện kết thúc hypercare; chỉ hết số ngày trên lịch không có nghĩa mọi nghĩa vụ bàn giao đã hoàn thành.

## 6. Quản lý phụ thuộc và điểm bàn giao

Trong thực tế, T không thể hoàn tất giao diện nếu N chưa cấp sandbox, hoặc K chưa phê duyệt mapping. Sổ phụ thuộc (dependency register) phải ghi: mã, bên giao, bên nhận, **đầu ra kiểm chứng được**, ngày cần, owner, trạng thái, ảnh hưởng nếu trễ, hành động và người quyết định.

| Mã | Bên giao → bên nhận | Kết quả phải có | Nếu trễ |
|---|---|---|---|
| DEP-01 | K → T | Chart of accounts, quy tắc hạch toán được kế toán trưởng duyệt | T không thể chốt cấu hình tài chính |
| DEP-02 | N → T | Sandbox, API spec đúng phiên bản, quyền gọi thử được kiểm tra | Chậm phát triển và SIT |
| DEP-03 | K → T | Mapping master data và mẫu dữ liệu đã xử lý thông tin nhạy cảm | Không chạy migration thử đáng tin cậy |
| DEP-04 | T → K | Kịch bản UAT, dữ liệu thử, cách ghi lỗi | K không thể nghiệm thu đúng lịch |
| DEP-05 | T/N → K | Readiness checklist, runbook, kết quả thử và đối soát | Chưa đủ cơ sở go/no-go |

Người giao xác nhận đã cung cấp; người nhận kiểm tra **đã sử dụng được**. “Đã gửi tài liệu” chưa có nghĩa cấu hình truy cập hoạt động; “đã gửi bản dữ liệu” chưa có nghĩa đủ khóa và trường. Các yêu cầu hoặc phụ thuộc có nguy cơ chặn đường găng cần có mốc quyết định và tuyến escalation trước hạn.

```mermaid
flowchart LR
    K[Khách hàng: yêu cầu, dữ liệu, phê duyệt] -->|Yêu cầu và mapping đã ký| T[Bên triển khai: cấu hình, tích hợp, SIT]
    N[Nhà cung cấp ERP: sản phẩm, API, SLA] -->|Sandbox, tài liệu, hỗ trợ| T
    T -->|Thiết kế, thử nghiệm, đối soát| K
    T -->|Ticket lỗi API sản phẩm| N
    N -->|Bản sửa, phản hồi kỹ thuật| T
    K -->|Quyết định go/no-go| G[Go-live và vận hành]
    T -->|Runbook, tài liệu bàn giao| G
    N -->|Dịch vụ sản phẩm theo hợp đồng| G
```

Sơ đồ mô tả luồng phối hợp mẫu; bên kiểm soát hệ thống thực tế và cam kết hợp đồng quyết định ai có quyền thao tác sản xuất hoặc khôi phục dịch vụ.

## 7. Quyền quyết định, xử lý thay đổi và bất đồng

Quy trình dự án cần xác định **ai được quyết việc gì**:

| Cấp | Quyết định điển hình | Chủ thể |
|---|---|---|
| Chủ quy trình/chủ dữ liệu | Phê duyệt quy tắc nghiệp vụ, xử lý dữ liệu sai, ký UAT | Người có thẩm quyền của K |
| Trưởng kỹ thuật/PM | Phân công xử lý lỗi, sắp xếp công việc trong phạm vi đã ký | Đầu mối các bên theo cơ chế điều hành |
| Hội đồng thay đổi (CCB) | Bổ sung giao diện, yêu cầu mới, thay đổi tiến độ/phí | Người duyệt CR theo thẩm quyền và hợp đồng |
| Sponsor/ban chỉ đạo | Tăng trần ngân sách, đổi mục tiêu lớn, chấp nhận rủi ro cao, go/no-go | Đại diện có thẩm quyền của K và tham vấn liên quan |

**Quy trình Change Request (CR):**

1. Ghi yêu cầu với mã, lý do, người đề xuất, gói SOW, quy trình và chức năng bị ảnh hưởng.
2. K đánh giá nhu cầu/giá trị, dữ liệu và nguồn lực nội bộ; T đánh giá cấu hình, tích hợp, SIT và công sức; N đánh giá tính năng, license, giới hạn nền tảng/SLA.
3. Cộng tác động trên **phạm vi, chi phí, lịch, bảo mật, dữ liệu, kiểm thử, vận hành và rủi ro**, nêu cả lựa chọn hoãn/bỏ.
4. Người được phân quyền phê duyệt theo quy định; ký phụ lục/đơn hàng nếu cần trước khi làm.
5. Cập nhật SOW, kế hoạch, RACI, test case và ngân sách có phiên bản, giữ baseline cũ để kiểm tra thay đổi.

**Không phải mọi phát sinh đều tính thêm tiền.** Nếu chức năng đã có tiêu chí chấp nhận trong SOW mà thực hiện sai, đó có thể là lỗi cần sửa trong nghĩa vụ hiện hữu. Nếu khách hàng thêm quy trình chưa thuộc phạm vi, đó có thể là CR. Phải đối chiếu văn bản đã duyệt, hợp đồng, kết quả test và quy tắc bảo hành, không phân loại theo tuyên bố một phía.

Khi tranh chấp về trách nhiệm, dùng **SOW, quy tắc ưu tiên tài liệu đã ký, fit-gap register, decision log, defect log, CR và hồ sơ nghiệm thu** để xác định việc nào đã được giao, tiêu chí nào chưa đạt và nguyên nhân. Tuyến xử lý nên đi từ đầu mối kỹ thuật → PM hai bên → người duyệt thay đổi/ban chỉ đạo → cơ chế giải quyết theo hợp đồng. Không tự mặc định RACI có hiệu lực cao hơn điều khoản hợp đồng.

### Mẫu nhật ký quyết định

| Trường | Ví dụ minh họa |
|---|---|
| Mã quyết định | DEC-027 |
| Vấn đề | ERP chặn hóa đơn khi thiếu mã số thuế của khách hàng |
| Lựa chọn | A: chặn và sửa dữ liệu; B: cho qua hàng chờ xử lý |
| Phân tích | Ảnh hưởng tuân thủ, tác nghiệp, dữ liệu và tích hợp |
| Người quyết định | Kế toán trưởng K theo ủy quyền |
| Người tham vấn | N, T, chủ dữ liệu và bảo mật |
| Kết luận và hiệu lực | Chọn phương án được phê duyệt theo biên bản dự án |
| Liên kết | GAP-044, INT-SALES-01, UAT-FIN-011 |

## 8. Điều phối sự cố xuyên hệ thống và xác định chủ sở hữu lỗi

Cần phân biệt **incident owner** (người điều phối tiếp nhận, cập nhật và khôi phục dịch vụ) với **resolution owner** (bên sửa nguyên nhân thuộc thành phần mình kiểm soát). Một ticket có thể cần nhiều nhóm sửa việc khác nhau nhưng phải có một người theo dõi tiến độ tổng thể; quy tắc phân loại mức độ ảnh hưởng, thời gian phản hồi, cập nhật và hỗ trợ ngoài giờ phải có trong SLA/SOW.

Giả sử sau go-live CRM gửi 150 đơn, ERP ghi nhận 145. Cần xem danh sách mã giao dịch, log API theo từng chặng, timestamp, dữ liệu đầu vào, mã lỗi, số lần retry, trạng thái hạch toán và xem đã tạo trùng hay chưa.

1. **K** xác nhận tác động nghiệp vụ, ưu tiên xử lý, quy tắc thủ công tạm thời (nếu cần) và đầu mối truyền thông.
2. **T** truy luồng, thu bằng chứng và phân loại lỗi mapping, retry, xác thực, dữ liệu sai, quota hoặc lỗi ERP chuẩn.
3. Nếu dữ liệu nguồn không hợp lệ, **K** sửa/quyết định nghiệp vụ; T phát lại theo runbook và chỉ khi không tạo trùng.
4. Nếu API chuẩn ERP lỗi, **N** tiếp nhận ticket và khắc phục theo hợp đồng; T kiểm thử lại giao diện.
5. **K và T** đối soát kết quả: đủ các đơn **hợp lệ** được xử lý đúng một lần, những đơn bị từ chối phải có lý do và quyết định xử lý riêng. Không “nạp cho đủ 150” nếu có đơn không hợp lệ.

| Nguyên nhân | Bằng chứng | Bên thường phụ trách |
|---|---|---|
| Thiếu mã khách hàng/đơn vị tính | Dòng nguồn, mapping, quy tắc validation | K quyết dữ liệu; T hỗ trợ kỹ thuật |
| Transform hoặc retry gây lỗi/trùng | Log message, code, correlation ID, unit test | T |
| API chuẩn trả sai tài liệu hoặc sập dịch vụ | API request/response đã lọc bí mật, phiên bản, ticket | N |
| ERP cấu hình khác blueprint đã duyệt | Cấu hình có phiên bản, design sign-off | Bên cấu hình theo SOW, thường T |
| Token/chứng chỉ hết hạn | Log truy cập, thời hạn, bảng owner credential | Bên được giao quản lý credential |
| Yêu cầu chưa từng được thống nhất | Fit-gap register, SOW và decision log | K quyết định, các bên đánh giá CR |

Khi chưa xác định được nguyên nhân, incident owner vẫn giữ trách nhiệm điều phối và thông báo; không thể đóng ticket chỉ vì đã chuyển nó sang queue của bên khác.

## 9. Tiêu chí nghiệm thu và bằng chứng bàn giao

**Bàn giao kỹ thuật** và **nghiệm thu nghiệp vụ** là hai trạng thái khác nhau. Có code chạy không có nghĩa người dùng đã kiểm tra quy trình; đạt UAT không tự chứng minh dữ liệu chuyển đổi có thể truy vết và đối soát số dư.

| Gói việc | Bằng chứng tối thiểu | Bên chấp nhận |
|---|---|---|
| Blueprint/fit-gap | Quy trình, gap, lựa chọn cấu hình hoặc tùy chỉnh, sign-off | Chủ quy trình K |
| Phân quyền | Role matrix, SoD, test được phép/bị cấm, nhật ký phê duyệt | Chủ quy trình và an ninh/kiểm soát K |
| Tích hợp | Interface contract, mapping, SIT, log lỗi và đối soát | Chủ hệ thống K theo ủy quyền |
| Migration | Số bản ghi, số dư, chênh lệch, dữ liệu lỗi, phương án xử lý | Chủ dữ liệu/tài chính K |
| UAT | Bộ test liên phòng ban, kết quả, lỗi tồn và biên bản | Chủ quy trình nghiệp vụ K |
| Cutover | Runbook, diễn tập, checklist go/no-go, smoke test | Nhóm go-live do K chỉ định |
| Hypercare và handover | Runbook vận hành, ticket tồn, SLA, quyền truy cập, lịch trực hỗ trợ | Chủ vận hành K |

Trạng thái hồ sơ nên phân biệt **Submitted → Under review → Accepted / Conditionally accepted / Rejected**. Chấp nhận có điều kiện phải ghi danh sách ngoại lệ, mức ảnh hưởng, phương án khắc phục, hạn chót và người duyệt phù hợp. Không dùng ngoại lệ “được chấp nhận” để che sai số dư hoặc rủi ro truy cập nghiêm trọng nếu người ký không có thẩm quyền chấp nhận rủi ro.

Hợp đồng cần quy định thời gian xem xét khi đã đủ hồ sơ, người có quyền ký, cách xử lý ý kiến, điều khoản nghiệm thu mặc định nếu có, liên kết nghiệm thu với thanh toán và điều kiện khắc phục lỗi sau ký. Nghiệm thu deliverable theo SOW có thể hoàn tất trước khi KPI hiệu quả vận hành dài hạn được đo đủ; chỉ gắn hai loại điều kiện với nhau nếu đã thống nhất từ đầu.

## 10. Quyền dữ liệu, bảo mật và sở hữu tài sản bàn giao

Phân định trách nhiệm còn bao gồm **ai được phép truy cập và giữ dữ liệu**:

- **Dữ liệu ERP và dữ liệu cá nhân:** xác định quyền, phạm vi xử lý, nơi lưu, thời hạn lưu, quyền xuất/xóa, quy trình báo sự cố; xử lý theo hợp đồng và yêu cầu pháp luật áp dụng. N/T không mặc nhiên được dùng dữ liệu K cho dự án khác.
- **Mã và cấu hình:** phân biệt mã sản phẩm chuẩn thuộc N, extension do T phát triển, script migration, mapping, tài liệu nghiệp vụ và thư viện bên thứ ba. Ghi rõ quyền sử dụng, bàn giao source, giới hạn sở hữu, quyền bảo trì và nghĩa vụ hỗ trợ chuyển nhà cung cấp.
- **Tài khoản và secret:** người cấp, người phê duyệt, người vận hành, thời hạn thu hồi, quay vòng khóa, audit log; ưu tiên tài khoản theo cá nhân/ứng dụng có định danh rõ.
- **Môi trường thử:** dữ liệu giả lập hoặc masking theo chính sách, điều kiện truy cập của nhà thầu, yêu cầu xóa dữ liệu tạm khi bàn giao.
- **Backup và khôi phục:** ai vận hành sao lưu, kiểm thử phục hồi, ai phê duyệt mục tiêu RTO/RPO và ai có quyền thao tác trong sự cố.
- **Kết thúc hợp đồng:** thời điểm cấp bản xuất dữ liệu, định dạng, bản cấu hình, tài liệu tích hợp, lịch chuyển tiếp và bằng chứng xóa dữ liệu bên nhận không còn quyền giữ.

**Trách nhiệm phải đi cùng quyền kiểm soát.** Không giao T cam kết khôi phục tenant SaaS trong vài giờ nếu chỉ N được quyền vận hành tenant; cũng không mặc định N sửa code tùy chỉnh T chưa chuyển giao.

## 11. Trường hợp hợp đồng đặc biệt

**N cũng là T:** cùng một pháp nhân vẫn cần tách nhóm sản phẩm, nhóm triển khai, nhóm hỗ trợ trong phụ lục. Việc phân nhóm nội bộ không xóa trách nhiệm hợp đồng tổng thể của nhà thầu đối với K. Chỉ rõ một đầu mối escalation và tránh đẩy ticket qua lại giữa các đội.

**T dùng nhà thầu phụ:** hợp đồng phải quy định phạm vi được giao, quyền truy cập, bảo mật và kiểm soát chất lượng. Việc thuê ngoài không tự động chuyển nghĩa vụ của nhà thầu chính đối với K; cần kiểm tra điều khoản đã ký.

**Bên thứ tư sở hữu CRM/WMS/ngân hàng:** T cần API, sandbox và đầu mối kỹ thuật. K phải bảo đảm quyền làm việc với bên thứ tư và các cam kết phản hồi, vì hợp đồng K–T không ràng buộc họ. T chỉ có thể chịu trách nhiệm những thành phần nằm trong quyền kiểm soát hoặc nghĩa vụ của mình.

**Quy định địa phương hoặc thuế/kế toán:** K xác định yêu cầu nghiệp vụ và xin tư vấn chuyên môn khi cần; N công bố khả năng và giới hạn sản phẩm; T cấu hình theo rule đã được phê duyệt. Thay đổi luật hoặc nghĩa vụ ngoài phạm vi phải được đánh giá tác động, không tự mặc định mọi rủi ro pháp lý thuộc T.

## 12. Tình huống tổng hợp và bài tập

**Tình huống giả định:** Doanh nghiệp A triển khai ERP với B là nhà cung cấp SaaS và C là bên tích hợp. A có 12.000 mã mặt hàng; 300 bản ghi trùng hoặc mâu thuẫn đơn vị tính. Trong SIT, CRM gửi 200 đơn nhưng ERP chỉ ghi nhận 194. C nói A chưa phê duyệt mapping; B cho biết API chuẩn đang hoạt động bình thường.

Theo SOW, **C** thực hiện profiling, đề xuất mapping, viết ETL, tích hợp, SIT và báo cáo đối soát; **C không được tự thay quyết định master data của A**. **B** phải cung cấp API spec, sandbox và xử lý lỗi API chuẩn theo hợp đồng. **A** chỉ định chủ dữ liệu và chủ quy trình làm người duyệt.

| Công việc | Ai thực hiện | Ai quyết định/chấp nhận | Bằng chứng |
|---|---|---|---|
| Rà 300 mã mâu thuẫn | C profiling, A đối chiếu | Chủ dữ liệu A | Báo cáo lỗi từng mã |
| Chọn quy tắc hợp nhất, chuẩn đơn vị | A quyết định, C tư vấn | Chủ dữ liệu A | Mapping được ký |
| Chạy lại ETL theo mapping đã duyệt | C | A xác nhận ý nghĩa số liệu | Log và báo cáo migration |
| Truy 6 đơn chưa vào ERP | C điều phối; B/A cung cấp log | Chủ lỗi sau khi có bằng chứng | Correlation ID, request/response, root cause |
| Sửa lỗi API chuẩn (nếu có) | B | B chịu trách nhiệm sản phẩm | Ticket, bản sửa, retest |
| Sửa mapping/retry của tích hợp (nếu có) | C | C chịu trách nhiệm kỹ thuật; A nghiệm thu | Code, unit test, SIT |
| Chấp nhận kết quả UAT | A kiểm thử với C hỗ trợ | Chủ quy trình A | UAT sign-off, danh sách ngoại lệ |

**Điểm cần phân biệt:** B tuyên bố API hoạt động bình thường chưa đủ chứng minh lỗi thuộc C; phải so request/response cụ thể. C không thể thoái thác trách nhiệm profiling thuộc SOW chỉ vì dữ liệu do A sở hữu. K cần quyết định dữ liệu đúng, còn T phải hoàn thành sản phẩm kỹ thuật theo rule đã được duyệt.

### Câu hỏi thực hành

1. Ai có quyền quyết định hai mã hàng có được hợp nhất? Ai tạo công cụ nạp dữ liệu?
2. Với 6 đơn thiếu, phải thu thập bằng chứng gì trước khi quy lỗi cho B, C hay A?
3. A yêu cầu thêm luồng ERP → CRM để cập nhật giao hàng, chưa có trong SOW. Cần xử lý như thế nào?
4. C bàn giao code kết nối nhưng gửi lặp một mã đơn tạo hai đơn ERP. Có thể nghiệm thu ngay không?
5. Vì sao bên tự chạy migration không nên tự ký xác nhận số dư nghiệp vụ?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Chủ dữ liệu **A** quyết định ý nghĩa/hợp nhất; **C** làm mapping, script và chạy theo SOW sau khi A duyệt.
2. Cần mã tương quan, log từng chặng, timestamp, dữ liệu đầu vào đã loại thông tin nhạy cảm, mã lỗi, quota/timeout, log mapping/retry, trạng thái ghi nhận, kiểm tra trùng. Mỗi nguyên nhân có bên sửa tương ứng.
3. Ghi **CR/SOW bổ sung**, đánh giá tính năng, API, công sức, giá, lịch, bảo mật, SIT/UAT, trách nhiệm vận hành và phê duyệt theo thẩm quyền trước khi thực hiện.
4. Nếu điều kiện đã duyệt yêu cầu chống trùng, **chưa đạt nghiệm thu**; phải sửa, test lại và đối soát. Giao code không đủ chứng minh đáp ứng nghiệp vụ.
5. **A** sở hữu ý nghĩa kinh doanh của số dư, tồn kho, công nợ và quyết định ngoại lệ. **C** có thể chứng minh nạp/transform đúng về kỹ thuật nhưng không tự phán định một khoản công nợ là hợp lệ.

</details>

## 13. Checklist áp dụng ngay cho PM và chủ hợp đồng

1. **Lập danh sách bên liên quan:** có sponsor, chủ quy trình, chủ dữ liệu, IT/bảo mật, N, T, nhà cung cấp hệ thống vệ tinh, đầu mối và người thay thế.
2. **Khóa phạm vi SOW:** mỗi gói có mã, deliverables, in/out of scope, giả định, đầu vào, tiến độ, giá, điều kiện nghiệm thu.
3. **Duyệt RACI:** đúng một A cho mỗi hoạt động; tách phê duyệt nghiệp vụ, thao tác kỹ thuật, nghiệm thu hợp đồng và vận hành.
4. **Đăng ký phụ thuộc:** API, sandbox, quyền, dữ liệu, mapping, thời gian cung cấp, người nhận và điều kiện kiểm tra “dùng được”.
5. **Rõ trách nhiệm dữ liệu và bảo mật:** ai làm sạch, ai duyệt, ai nạp, ai đối soát, ai quản lý token, ai thu hồi quyền và xóa dữ liệu.
6. **Rõ SIT/UAT, cutover và go/no-go:** kịch bản bắt buộc, trạng thái lỗi, cửa sổ dừng hệ thống, biện pháp khôi phục, đầu mối ký.
7. **Rõ quy trình thay đổi và hỗ trợ:** CR, escalation, defect ownership, SLA, điều kiện kết thúc hypercare và bàn giao runbook.
8. **Rõ quyền sau hợp đồng:** tài liệu, mã, dữ liệu xuất, sở hữu trí tuệ, bảo hành, bảo trì và cơ chế chuyển nhà cung cấp.

Khi một hoạt động có **người chịu trách nhiệm cuối cùng, người thực hiện, đầu vào, tiêu chí nghiệm thu và bằng chứng**, mỗi bên hiểu chính xác phần việc của mình và cách bàn giao cho bên tiếp theo. Việc phân định sớm làm giảm khoảng trống trách nhiệm trong tích hợp, dữ liệu, phân quyền, kiểm thử và vận hành — những nơi rủi ro ERP thường xuất hiện rõ nhất khi chuyển sang sản xuất.
