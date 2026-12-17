# Baseline phạm vi và quản lý phiên bản tài liệu

## 1. Vì sao dự án ERP cần baseline và kiểm soát phiên bản?

Trong **ERP_IMPLEMENTATION**, phạm vi, yêu cầu nghiệp vụ, thiết kế, cấu hình, tích hợp, dữ liệu, kiểm thử và nghiệm thu liên kết chặt chẽ với nhau. Một thay đổi tưởng nhỏ như bổ sung trường bắt buộc trên đơn mua có thể ảnh hưởng đến biểu mẫu, quyền, API, dữ liệu lịch sử, báo cáo, đào tạo và lịch go-live. Nếu các nhóm làm việc từ những bản tài liệu khác nhau, dự án dễ phát sinh cấu hình không đúng quyết định, kiểm thử sai tiêu chí hoặc nghiệm thu một kết quả mà chủ quy trình chưa từng chấp thuận.

**Baseline** là một tập hợp nội dung đã được xác định phiên bản, xem xét và phê duyệt để dùng làm mốc kiểm soát. Nó trả lời câu hỏi: **tại thời điểm này, dự án đã cam kết làm gì, theo yêu cầu nào, tài liệu nào là căn cứ và ai có quyền thay đổi?**

**Quản lý phiên bản tài liệu** là cách nhận diện, ghi lại, rà soát, phê duyệt, phát hành, thay thế và lưu lịch sử các tài liệu dự án. Mục tiêu là mọi người sử dụng đúng bản có hiệu lực, có thể truy ngược quyết định và chứng minh thay đổi được phê duyệt.

Hai hoạt động bổ trợ nhau:

- Baseline xác định **nội dung nào đã được chốt**.
- Quản lý phiên bản xác định **bản nào đang có hiệu lực, đã thay đổi ra sao và ai phê duyệt**.
- Kiểm soát thay đổi đảm bảo nội dung baseline chỉ đổi theo quy trình có đánh giá tác động và thẩm quyền.

Nếu chỉ đánh số phiên bản mà không có phê duyệt, tài liệu vẫn chưa phải baseline. Nếu đã ký baseline nhưng không quản lý phiên bản, các nhóm có thể tiếp tục dùng bản cũ hoặc tự sửa bản đã duyệt.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt baseline phạm vi, yêu cầu, thiết kế, cấu hình, lịch trình và chi phí trong dự án ERP.
2. Xác định tài liệu, nội dung, chủ sở hữu và cấp phê duyệt cần thiết để thiết lập từng baseline.
3. Thiết kế mã tài liệu, quy tắc phiên bản, trạng thái, lịch sử sửa đổi và nơi lưu bản chính thức.
4. Lập ma trận truy vết từ phạm vi đến yêu cầu, thiết kế, cấu hình, test case và nghiệm thu.
5. Xử lý yêu cầu thay đổi bằng phân tích tác động, phê duyệt, cập nhật tài liệu và phát hành phiên bản mới.
6. Ngăn việc dùng nhầm bản nháp, bản hết hiệu lực hoặc tài liệu chưa được phê duyệt trong cấu hình, UAT và cutover.

## 2. Phân biệt các loại baseline trong triển khai ERP

Không nên dùng từ “baseline” như thể dự án chỉ có một tệp duy nhất. Mỗi baseline kiểm soát một khía cạnh và có liên kết với nhau.

| Loại baseline | Nội dung được chốt | Tài liệu/đầu ra thường dùng | Ví dụ trong ERP |
|---|---|---|---|
| **Baseline phạm vi (Scope Baseline)** | Phạm vi sản phẩm/dịch vụ, đầu ra bàn giao và cấu trúc công việc được duyệt. | Scope statement, WBS và WBS dictionary hoặc tài liệu tương đương. | Phân hệ tài chính, mua hàng, kho; pháp nhân/kho thuộc đợt 1; các tích hợp trong phạm vi. |
| **Baseline yêu cầu (Requirements Baseline)** | Yêu cầu đã được phân loại, ưu tiên, xác nhận và có tiêu chí chấp nhận. | Danh mục yêu cầu, business rules, use cases, acceptance criteria. | Đơn mua phải có phê duyệt độc lập; nhập kho ghi nhận đúng số thực nhận. |
| **Baseline quy trình/thiết kế (Process/Design Baseline)** | Quy trình to-be, ngoại lệ, vai trò, dữ liệu, báo cáo và quyết định fit–gap. | Sơ đồ quy trình, functional design, solution design, ma trận vai trò. | Quy trình PO–GR–invoice và quy tắc đối chiếu ba chứng từ. |
| **Baseline cấu hình (Configuration Baseline)** | Cấu hình ERP, tiện ích, phiên bản, tham số và thành phần kỹ thuật được duyệt. | Configuration workbook, manifest, danh mục package/add-on, cấu hình môi trường. | Tuyến phê duyệt, kho/vị trí, tài khoản, thuế, workflow và API version. |
| **Baseline lịch trình (Schedule Baseline)** | Mốc, thời lượng, phụ thuộc và kế hoạch nguồn lực được duyệt. | Project schedule, milestone plan, release/wave plan. | Hoàn tất fit–gap, UAT, diễn tập chuyển đổi, cutover và go-live. |
| **Baseline chi phí (Cost Baseline)** | Ngân sách được phân bổ theo phạm vi và kỳ, cùng dự phòng theo quy chế. | Budget, cost breakdown, cash-flow forecast. | License, tư vấn, tích hợp, di chuyển dữ liệu, đào tạo và hypercare. |

### 2.1. Quan hệ giữa phạm vi và yêu cầu

**Phạm vi** mô tả dự án sẽ cung cấp những gì và giới hạn ở đâu. **Yêu cầu** mô tả năng lực, quy tắc hoặc điều kiện mà đầu ra phải đáp ứng. Ví dụ:

- Phạm vi: triển khai quản lý mua hàng và nhận kho cho pháp nhân A tại kho K01 trong đợt 1.
- Yêu cầu: hệ thống phải ghi nhận số lượng thực nhận theo mã hàng, kho, vị trí và lô; chứng từ nháp không làm tăng tồn đã ghi nhận.
- Tiêu chí chấp nhận: khi PO-08 là 100 chiếc và phiếu nhận hợp lệ là 60 chiếc, tồn tăng đúng 60, PO còn mở 40; dữ liệu đối chiếu được theo khóa chứng từ.

Một yêu cầu không có liên kết phạm vi có thể dẫn đến làm thêm ngoài hợp đồng. Một phạm vi chỉ ghi tên phân hệ mà không có yêu cầu và đầu ra nghiệm thu sẽ quá mơ hồ để kiểm soát.

### 2.2. Baseline không đóng băng mọi hoạt động

Sau khi phê duyệt, dự án vẫn có thể phát hiện yêu cầu mới, thay đổi pháp lý, vấn đề dữ liệu hoặc giới hạn sản phẩm. Baseline là **mốc so sánh để đánh giá thay đổi**, không phải tuyên bố rằng thiết kế không bao giờ được sửa. Khi có thay đổi, dự án phải xác định phần nào bị ảnh hưởng, ai có quyền quyết định và cách cập nhật bản có hiệu lực.

## 3. Thiết lập Scope Baseline

Scope Baseline cần trả lời rõ **đầu ra nào thuộc cam kết dự án, đơn vị nào nằm trong phạm vi, công việc nào bị loại trừ và điều kiện nào để nghiệm thu**.

### 3.1. Ba thành phần chính

| Thành phần | Cần có | Câu hỏi kiểm tra |
|---|---|---|
| **Scope Statement** | Mục tiêu, sản phẩm/dịch vụ, phân hệ, pháp nhân, địa điểm, quy trình, tích hợp, giả định, ràng buộc, loại trừ và tiêu chí nghiệm thu cấp cao. | Dự án triển khai cho những công ty/kho nào? Lịch sử bao nhiêu năm được chuyển? Hệ thống nào được giữ? |
| **WBS** | Phân rã đầu ra và công việc đến mức có thể giao chủ, ước lượng và theo dõi. | Có đầu việc riêng cho profiling dữ liệu, làm sạch, tích hợp, UAT, đào tạo, cutover và hỗ trợ không? |
| **WBS Dictionary** | Mô tả gói công việc, đầu vào, đầu ra, chủ, giả định, điều kiện hoàn tất và ranh giới. | “Di chuyển dữ liệu” bao gồm những đối tượng, số lần nạp thử, đối soát và biên bản nào? |

WBS là cấu trúc phân rã công việc/đầu ra, không phải danh sách hoạt động rời rạc không có kết quả. Mỗi gói công việc cần có đầu ra kiểm chứng được.

### 3.2. Ví dụ Scope Statement rút gọn

Giả sử dự án thương mại triển khai ERP theo đợt:

| Nội dung | Baseline phạm vi mẫu |
|---|---|
| Mục tiêu | Thống nhất quy trình mua hàng, kho, bán hàng và kế toán cho pháp nhân A. |
| Địa điểm | Trụ sở và kho K01, K02 trong đợt 1. |
| Quy trình | Procure-to-Pay, Order-to-Cash, quản lý tồn, ghi nhận sổ cái và khóa sổ. |
| Dữ liệu | Danh mục khách hàng, nhà cung cấp, hàng hóa, kho, số dư mở và giao dịch đang mở được liệt kê trong data scope. |
| Tích hợp | CRM, dịch vụ hóa đơn và ngân hàng theo danh sách interface được duyệt. |
| Đầu ra | ERP production, cấu hình, giao diện, dữ liệu đã đối soát, tài liệu vận hành, đào tạo và biên bản nghiệm thu. |
| Loại trừ | Triển khai WMS chuyên sâu, thay CRM và mở rộng sang pháp nhân B trong đợt 1. |
| Điều kiện nghiệm thu cấp cao | UAT đạt, số dư/dữ liệu trọng yếu đối soát, quyền được xác nhận, cutover và bàn giao vận hành đạt tiêu chí đã duyệt. |

Đây chỉ là ví dụ minh họa. Dự án thực tế phải nêu rõ số lượng tích hợp, đối tượng dữ liệu, kỳ lịch sử, báo cáo, loại người dùng, môi trường, tiêu chuẩn dịch vụ và đầu ra cụ thể. Những cụm từ như “toàn bộ dữ liệu”, “tất cả báo cáo” hoặc “hỗ trợ đầy đủ” cần được định lượng.

### 3.3. Ví dụ WBS ở mức gói công việc

~~~text
1. Quản trị và thiết kế
   1.1 Khảo sát hiện trạng và fit-gap
   1.2 Chốt Scope/Requirements/Process Baseline
   1.3 Thiết kế giải pháp và phê duyệt
2. Cấu hình và phát triển
   2.1 Cấu hình tài chính, mua hàng, kho, bán hàng
   2.2 Phát triển/add-on được phê duyệt
   2.3 Tích hợp và giám sát giao diện
3. Dữ liệu
   3.1 Profiling và làm sạch
   3.2 Mapping và nạp thử
   3.3 Đối soát và phê duyệt số dư
4. Kiểm thử và chuyển đổi
   4.1 SIT và UAT
   4.2 Đào tạo và diễn tập cutover
   4.3 Go-live và hypercare
5. Bàn giao
   5.1 Tài liệu vận hành và chuyển giao
   5.2 Nghiệm thu và đóng dự án
~~~

Mỗi gói cần có WBS dictionary, ví dụ “3.3 Đối soát và phê duyệt số dư” phải nêu báo cáo nguồn, báo cáo đích, tài khoản/đối tượng/kho cần so, ngưỡng, người ký và biên bản đóng. Khi một đầu ra không có trong WBS hoặc scope statement, cần làm rõ đó là thiếu sót trong phân rã hay yêu cầu mở rộng.

## 4. Thiết lập Requirements Baseline

Requirements Baseline là danh sách yêu cầu đã được xác nhận đủ rõ để làm căn cứ thiết kế, cấu hình, kiểm thử và nghiệm thu. Nó không chỉ là một bảng Excel có cột mô tả.

### 4.1. Thuộc tính tối thiểu của một yêu cầu

| Trường | Ý nghĩa |
|---|---|
| **Requirement ID** | Mã duy nhất, không tái sử dụng cho yêu cầu khác. |
| Tên/mô tả | Một câu rõ chủ thể, hành vi hoặc điều kiện cần đáp ứng. |
| Loại | Business, functional, data, integration, security, reporting, non-functional, compliance hoặc transition. |
| Nguồn | Người/bộ phận, quy định, hợp đồng hoặc phát hiện fit–gap. |
| Lý do/giá trị | Vấn đề cần giải quyết hoặc kết quả mong muốn. |
| Phạm vi | Pháp nhân, quy trình, phân hệ, vai trò, địa điểm và wave áp dụng. |
| Ưu tiên | Ví dụ Must/Should/Could hoặc thang được dự án phê duyệt. |
| Tiêu chí chấp nhận | Điều kiện có thể quan sát/đo/kiểm tra để kết luận đạt. |
| Chủ sở hữu | Process owner hoặc người chịu trách nhiệm nghiệp vụ. |
| Trạng thái | Draft, under review, approved, deferred, rejected, superseded… theo quy ước dự án. |
| Liên kết | Quy trình, gap, thiết kế, cấu hình, test, defect, CR và biên bản nghiệm thu. |

### 4.2. Viết yêu cầu có thể kiểm thử

Yêu cầu yếu: **“Hệ thống phải quản lý tồn kho chính xác.”**

Yêu cầu rõ hơn: **“Với phiếu nhận hàng đã được xác nhận hợp lệ, hệ thống tăng tồn ghi nhận đúng số lượng theo pháp nhân, kho, mã hàng, đơn vị và lô; chứng từ nháp không làm tăng tồn ghi nhận. Số lượng đã nhận và còn mở của PO phải đối chiếu được bằng mã chứng từ nguồn.”**

Tiêu chí chấp nhận mẫu:

1. PO-08 có 100 chiếc.
2. GR-81 được xác nhận hợp lệ với 60 chiếc tại K01, lô L8.
3. Tồn ghi nhận tăng 60 chiếc; PO còn mở 40 chiếc.
4. Lưu nháp GR-82 không làm tăng tồn; xác nhận GR-82 40 chiếc làm tổng nhận thành 100.
5. Gửi lại cùng sự kiện GR-81 không tạo thêm một lần nhập.

Các con số trên là ví dụ để minh họa cách viết testable requirement. Khi dùng trong dự án, chủ quy trình phải xác nhận quy tắc ngày hiệu lực, vị trí, đơn vị, trạng thái và cơ chế chống trùng.

### 4.3. Phân loại và ưu tiên yêu cầu

| Loại | Ví dụ ERP | Người thường xác nhận |
|---|---|---|
| Business requirement | Rút ngắn thời gian khóa sổ, tăng khả năng truy vết. | Sponsor, process owner. |
| Functional requirement | Đối chiếu PO–nhận–hóa đơn; phê duyệt theo hạn mức. | Chủ quy trình, key user. |
| Data requirement | Trường mã hàng, đơn vị, lô, nguồn chuẩn, lịch sử và chất lượng. | Data owner/steward. |
| Integration requirement | API gửi đơn, retry, idempotency, cảnh báo và đối soát. | Integration owner, kiến trúc sư. |
| Security/control requirement | Phân quyền theo pháp nhân, SoD, log và truy cập tối thiểu. | Security, kiểm soát nội bộ, chủ dữ liệu. |
| Reporting requirement | Báo cáo tồn theo kho/lô, công nợ theo đối tác, KPI group. | Chủ báo cáo, kế toán, quản trị. |
| Non-functional requirement | Hiệu năng, sẵn sàng, RPO/RTO, dung lượng, giờ hỗ trợ. | IT operations, kiến trúc, process owner. |
| Compliance/transition requirement | Hóa đơn, lưu trữ, kiểm toán, cutover, lưu hệ thống cũ. | Pháp chế/thuế/kế toán và người có thẩm quyền. |

Ưu tiên phải phản ánh rủi ro và giá trị, không chỉ mức độ người yêu cầu mong muốn. Một yêu cầu bảo mật hoặc pháp định có thể là **cổng bắt buộc** dù số người dùng yêu cầu ít. Nếu dùng MoSCoW, dự án cần định nghĩa điều kiện Must/Should/Could/Won't và cách xử lý Won't; không dùng điểm ưu tiên thay cho phê duyệt phạm vi.

## 5. Thiết lập baseline quy trình, thiết kế và cấu hình

Sau khi yêu cầu được duyệt, nhóm triển khai chuyển chúng thành quy trình và giải pháp. Các tài liệu này cũng cần phiên bản và trạng thái riêng.

### 5.1. Baseline quy trình và thiết kế

Bao gồm:

- Sơ đồ as-is/to-be, luồng chính, ngoại lệ, điểm giao phòng ban và trạng thái chứng từ.
- Business rules, ngưỡng, điều kiện duyệt, ngày hiệu lực, xử lý hủy/trả và phục hồi lỗi.
- Vai trò, RACI, SoD, ma trận phê duyệt và quyền theo pháp nhân/kho.
- Data ownership, nguồn chuẩn, trường bắt buộc, mapping và quy tắc đối soát.
- Sơ đồ tích hợp, sự kiện, API/file, tần suất, retry, chống trùng và giám sát.
- Báo cáo, KPI, sổ kế toán, yêu cầu phi chức năng và tiêu chí nghiệm thu.

Process owner xác nhận quy trình nghiệp vụ; chủ dữ liệu xác nhận dữ liệu; kiến trúc/IT xác nhận phương án kỹ thuật; tài chính/kế toán và kiểm soát xác nhận các quy tắc thuộc chuyên môn của họ. Không dùng một chữ ký chung để thay thế các phê duyệt bắt buộc.

### 5.2. Baseline cấu hình

Cần xác định tối thiểu:

- Sản phẩm, phiên bản, edition/gói quyền, build hoặc commit khi có.
- Module/app/add-on và phiên bản phụ thuộc.
- Môi trường dev, test, UAT, production; tham số và dữ liệu cấu hình.
- Vai trò, quyền, workflow, biểu mẫu, tài khoản, thuế và quy tắc định giá.
- API, endpoint theo môi trường, mapping, lịch chạy và khóa chống trùng.
- Tệp cấu hình, script triển khai, thay đổi được duyệt và cách hoàn nguyên.

Không lưu mật khẩu, token hoặc bí mật truy cập trực tiếp trong tài liệu baseline. Ghi tham chiếu tới kho bí mật và quy trình cấp quyền được phê duyệt. Mọi cấu hình thay đổi phải truy ra **CR hoặc defect**, người thực hiện, môi trường và kết quả kiểm thử.

## 6. Quản lý phiên bản tài liệu: nhận diện, trạng thái và lịch sử

### 6.1. Mã tài liệu duy nhất

Một mã tài liệu nên có cấu trúc nhất quán, ví dụ:

~~~text
<PROJECT>-<DOMAIN>-<DOC-TYPE>-<SEQUENCE>

ERP01-P2P-BPD-001
ERP01-DATA-MAP-003
ERP01-INT-SPEC-002
ERP01-UAT-PLAN-001
~~~

Trong đó:

- PROJECT: mã dự án hoặc chương trình.
- DOMAIN: miền nghiệp vụ như P2P, O2C, FIN, INV, DATA, INT.
- DOC-TYPE: loại tài liệu như BPD (business process design), MAP, SPEC, PLAN, MAT (matrix).
- SEQUENCE: số duy nhất theo quy tắc quản lý tài liệu.

Mã này là **ví dụ quy ước**, không phải chuẩn bắt buộc. Mục tiêu là duy nhất, dễ tìm, ổn định qua các lần sửa. Không nhét mọi thông tin thay đổi như tên người, trạng thái hoặc ngày phát hành vào mã nếu chúng đã có trường metadata.

### 6.2. Quy tắc phiên bản

Doanh nghiệp có thể dùng quy ước số phiên bản sau:

| Phiên bản | Ý nghĩa tham khảo | Ví dụ |
|---|---|---|
| **0.x** | Bản đang soạn/thảo hoặc lấy ý kiến, chưa phải baseline được phê duyệt. | 0.1 bản đầu, 0.2 sau workshop. |
| **1.0** | Bản đầu tiên được phê duyệt/phát hành làm baseline. | Scope Baseline v1.0 được sponsor ký. |
| **1.1, 1.2** | Sửa đổi có kiểm soát nhưng không làm thay đổi cấu trúc cam kết cấp cao; vẫn phải được duyệt theo thẩm quyền. | Bổ sung mô tả hoặc làm rõ tiêu chí mà không đổi phạm vi. |
| **2.0** | Thay đổi lớn ảnh hưởng phạm vi, quy trình, yêu cầu hoặc tiêu chí nghiệm thu; phát hành baseline mới. | Thêm pháp nhân hoặc thay đổi mô hình tích hợp. |

Đây chỉ là quy ước gợi ý. Dự án phải ban hành chính sách rõ ràng về khi nào tăng major/minor, ai duyệt và có cần tái phê duyệt hay không. **Số phiên bản không tự nói lên trạng thái phê duyệt**: bản 1.2 vẫn có thể là draft nếu chưa được duyệt; bản 1.0 đã ký có thể bị superseded sau khi bản 2.0 hiệu lực.

### 6.3. Trạng thái vòng đời tài liệu

| Trạng thái | Ý nghĩa | Được sử dụng làm căn cứ cấu hình/UAT? |
|---|---|---|
| **Draft** | Đang soạn; nội dung có thể thay đổi. | Không. |
| **In Review** | Đang được các bên rà soát. | Không, trừ hoạt động review được chỉ định. |
| **Approved** | Đã được người có thẩm quyền phê duyệt đúng phiên bản. | Có, trong phạm vi và thời gian hiệu lực. |
| **Released/Effective** | Đã phát hành chính thức tới các nhóm sử dụng và có ngày hiệu lực. | Có. |
| **Superseded** | Đã bị phiên bản mới thay thế. | Không dùng cho công việc mới; giữ để truy lịch sử. |
| **Obsolete/Withdrawn** | Không còn áp dụng hoặc bị rút theo quyết định. | Không; phải ghi lý do và cách xử lý. |

Một số tổ chức gộp Approved và Released; điều quan trọng là phân biệt **đã ký** với **đã phát hành để dùng**. Nếu chữ ký hoàn tất nhưng người cấu hình chưa được thông báo, nguy cơ dùng sai bản vẫn tồn tại.

### 6.4. Metadata tối thiểu trên mỗi tài liệu

- Document ID, tên, loại, domain và phạm vi áp dụng.
- Version, trạng thái, ngày tạo, ngày cập nhật, ngày hiệu lực.
- Author, document owner, reviewer, approver và người phát hành.
- Mã baseline hoặc CR liên quan.
- Tài liệu đầu vào/phụ thuộc và danh sách tài liệu bị thay thế.
- Lịch sử sửa đổi: phiên bản, ngày, người sửa, nội dung thay đổi và lý do.
- Phân loại bảo mật, quyền truy cập, nơi lưu bản chính thức và thời hạn lưu.

### 6.5. Bảng lịch sử sửa đổi mẫu

| Version | Ngày | Người sửa | Nội dung thay đổi | Lý do/CR | Người duyệt | Trạng thái |
|---|---|---|---|---|---|---|
| 0.1 | 05/01/2026 | BA P2P | Soạn luồng mua–nhận–hóa đơn đầu tiên. | Workshop hiện trạng | Chưa duyệt | Draft |
| 0.2 | 12/01/2026 | BA P2P | Bổ sung xử lý nhận thiếu và hóa đơn vượt nhận. | Review kho/kế toán | Process owner review | In Review |
| 1.0 | 20/01/2026 | Document Controller | Phát hành baseline sau sign-off. | DEC-P2P-001 | Process owner + phê duyệt liên quan | Released |
| 1.1 | 03/02/2026 | BA P2P | Làm rõ tiêu chí đối soát, không đổi quy tắc đã duyệt. | CR-014 | Theo ma trận thẩm quyền | Released |

Các ngày và mã trong bảng chỉ là ví dụ. Trong dự án thật, lịch sử phải phản ánh chính xác hồ sơ, không được điền lùi ngày hoặc tạo chữ ký thay cho người phê duyệt.

## 7. Kho tài liệu chính thức và quy tắc phát hành

### 7.1. Một nguồn chính thức cho mỗi tài liệu

Mỗi tài liệu cần có **một vị trí bản chính thức** được dự án công bố. Có thể dùng hệ thống quản lý tài liệu, kho dự án, nền tảng cộng tác hoặc repository có kiểm soát quyền. Bản tải về hoặc bản đính kèm email không tự động trở thành bản chính thức.

Nguyên tắc:

1. Bản đang soạn có thể làm việc trong khu vực draft có quyền sửa.
2. Khi phê duyệt, phát hành một bản có version và metadata rõ ràng vào kho controlled.
3. Đánh dấu bản trước là superseded, giữ lại để truy vết nhưng không để nó xuất hiện như bản dùng hiện tại.
4. Gửi thông báo phát hành tới các nhóm liên quan và ghi nhận họ đã tiếp nhận.
5. Hạn chế quyền sửa bản Released; mọi thay đổi phải tạo revision/CR theo quy trình.

Không để một bản trên máy cá nhân, một bản trong email và một bản trên kho dự án cùng mang tên “final”. Nếu cần bản làm việc ngoại tuyến, ghi rõ **working copy** và cách đồng bộ về nguồn chính thức.

### 7.2. Phân quyền tài liệu

| Vai trò | Quyền thường dùng |
|---|---|
| Author | Tạo/sửa draft, đề xuất thay đổi. |
| Reviewer | Bình luận, yêu cầu sửa, xác nhận chuyên môn. |
| Approver | Phê duyệt đúng phạm vi thẩm quyền; không tự phê duyệt thay người khác. |
| Document Controller | Kiểm tra mã, phiên bản, metadata, trạng thái và phát hành. |
| Consumer/User | Đọc và sử dụng bản Released/Effective. |
| Auditor/Quality | Đọc lịch sử, bằng chứng phê duyệt và bản cũ theo quyền. |

Tách người soạn, người rà soát và người phê duyệt khi mức độ rủi ro hoặc chính sách yêu cầu. Không dùng quyền quản trị repository để tự động trao quyền phê duyệt nội dung nghiệp vụ.

### 7.3. Kiểm soát tài liệu từ bên ngoài

Tài liệu nhà cung cấp, hợp đồng, API specification, hướng dẫn sản phẩm hoặc gói localization cũng cần metadata:

- Nguồn và đơn vị phát hành.
- Phiên bản/ngày phát hành, ngày tải/nhận.
- Sản phẩm và phiên bản ERP áp dụng.
- Điều khoản sử dụng hoặc giấy phép khi liên quan.
- Người xác nhận phù hợp và ngày rà soát.

Tài liệu ngoài có thể thay đổi mà không theo lịch dự án. Khi nhà cung cấp phát hành bản mới, không tự động cập nhật thiết kế đã ký; phải đánh giá tác động và quyết định có tiếp nhận thay đổi hay không.

## 8. Ma trận truy vết: nối baseline với triển khai và nghiệm thu

Ma trận truy vết yêu cầu (Requirements Traceability Matrix – RTM) cho phép kiểm tra mỗi yêu cầu có nguồn, thiết kế, cấu hình, test và bằng chứng nghiệm thu hay chưa.

### 8.1. Chuỗi truy vết tối thiểu

~~~text
Business objective
   -> Scope/WBS
      -> Requirement ID
         -> Process/Design decision
            -> Configuration/Interface/Data mapping
               -> Test case
                  -> Test result/Defect
                     -> Acceptance evidence
                        -> Sign-off
~~~

### 8.2. Ví dụ RTM

| Scope/WBS | Requirement ID | Thiết kế/Quy tắc | Cấu hình/Đầu ra | Test ID | Bằng chứng nghiệm thu |
|---|---|---|---|---|---|
| WBS 2.1 – Mua hàng | REQ-P2P-001 | BR-APP-01: PO thuộc ngưỡng cần duyệt phải có người duyệt độc lập. | Workflow và role matrix. | TC-APP-001 | Nhật ký tạo/duyệt bằng hai tài khoản, kết quả chặn tự duyệt. |
| WBS 2.2 – Nhận kho | REQ-INV-004 | BR-GR-02: chỉ phiếu nhận hợp lệ làm tăng tồn ghi nhận. | Cấu hình trạng thái nhận và kho. | TC-GR-004 | Báo cáo tồn trước/sau, chứng từ và sổ biến động. |
| WBS 2.3 – Công nợ | REQ-AP-006 | BR-AP-03: đối chiếu PO–GR–Invoice theo dung sai được duyệt. | Quy tắc matching và trạng thái chặn. | TC-AP-006 | Hóa đơn hợp lệ/ngoại lệ, log và báo cáo công nợ. |
| WBS 3.2 – Dữ liệu | REQ-DATA-002 | DATA-RULE-01: mã hàng duy nhất theo quy tắc chuẩn. | Mapping và kiểm tra dữ liệu. | TC-DATA-002 | Báo cáo trùng, bảng ánh xạ và biên bản chủ dữ liệu. |
| WBS 2.3 – Tích hợp | REQ-INT-003 | INT-RULE-02: gửi lại cùng sự kiện không tạo giao dịch kép. | Khóa nguồn và cơ chế idempotency. | TC-INT-003 | Log thông điệp, khóa nguồn, kết quả đối chiếu. |

RTM cần hỗ trợ cả hai chiều:

- **Forward traceability:** từ mục tiêu/phạm vi đến yêu cầu, thiết kế, test và nghiệm thu để bảo đảm không bỏ sót đầu ra.
- **Backward traceability:** từ cấu hình, test hoặc yêu cầu phát sinh ngược về nhu cầu và phê duyệt để phát hiện công việc ngoài phạm vi hoặc không có căn cứ.

Nếu một test case không truy về yêu cầu, có thể là kiểm soát cần thiết chưa được ghi thành yêu cầu hoặc là test ngoài phạm vi. Nếu một yêu cầu không có test/biên bản nghiệm thu, chưa có bằng chứng nó đã được đáp ứng.

## 9. Kiểm soát thay đổi baseline

Khi yêu cầu thay đổi sau khi baseline được duyệt, cần thực hiện **Change Request (CR)**. Không sửa thẳng file Released rồi thông báo bằng tin nhắn.

### 9.1. Nội dung một CR

| Trường | Nội dung |
|---|---|
| CR ID | Mã duy nhất, ví dụ CR-ERP-014. |
| Người đề xuất/ngày | Ai đề nghị, ngày ghi nhận. |
| Vấn đề và lý do | Quy định thay đổi, rủi ro, nhu cầu vận hành hoặc phát hiện mới. |
| Baseline/tài liệu bị ảnh hưởng | Scope, requirement, design, config, schedule, cost và version liên quan. |
| Phương án | Chấp nhận, điều chỉnh, hoãn, thay thế hoặc từ chối. |
| Tác động | Nghiệp vụ, dữ liệu, quyền, tích hợp, bảo mật, kiểm thử, đào tạo, cutover và vận hành. |
| Ước lượng | Công sức, chi phí, thời gian, phụ thuộc và rủi ro. |
| Chủ chuyên môn | Process owner, data owner, kiến trúc, kế toán, bảo mật… |
| Cấp phê duyệt | Theo ma trận thẩm quyền và charter dự án. |
| Kế hoạch thực hiện | Tài liệu sửa, version mới, cấu hình, test và truyền thông. |
| Trạng thái/kết quả | Submitted, impact assessed, approved/rejected, implemented, verified, closed. |

### 9.2. Quy trình CR

~~~mermaid
flowchart TD
    A["Ghi nhận yêu cầu thay đổi"] --> B["Kiểm tra phạm vi và tính đầy đủ"]
    B --> C["Phân tích tác động đến baseline"]
    C --> D["Tham vấn chủ nghiệp vụ và chuyên môn"]
    D --> E{"Cấp có thẩm quyền phê duyệt?"}
    E -->|Không duyệt| F["Từ chối/hoãn, lưu lý do"]
    E -->|Duyệt| G["Cập nhật tài liệu và phiên bản"]
    G --> H["Cập nhật cấu hình, kế hoạch, RTM và test"]
    H --> I["Kiểm thử và xác minh"]
    I --> J["Phát hành baseline mới, thông báo và đóng CR"]
~~~

Thay đổi khẩn cấp có thể cần cơ chế xử lý nhanh, nhưng vẫn phải ghi người phê duyệt, phạm vi, lý do, kiểm soát bù và hậu kiểm. Không dùng từ “khẩn” để bỏ qua nhật ký hoặc hợp thức hóa cấu hình đã tự ý thay.

### 9.3. Phân biệt CR và defect

| Tình huống | Phân loại | Xử lý |
|---|---|---|
| Cấu hình không đúng yêu cầu đã duyệt | **Defect** | Sửa để đạt baseline, kiểm thử lại; không tính thành thay đổi phạm vi nếu không đổi yêu cầu. |
| Người dùng yêu cầu thêm trường mới chưa có trong baseline | **CR** | Phân tích giá trị, phạm vi, dữ liệu, giao diện, chi phí và phê duyệt. |
| Tài liệu sai so với quyết định đã ký | **Document correction/defect** | Sửa theo kiểm soát tài liệu, xác minh không đổi nội dung quyết định. |
| Yêu cầu pháp lý mới làm thay đổi quy trình | **CR có tác động tuân thủ** | Xác minh chuyên môn, đánh giá phạm vi/chi phí/tiến độ và phê duyệt. |
| Bản vá ERP gây lỗi chức năng đã đạt | **Defect/change kỹ thuật** | Đánh giá phiên bản, test hồi quy, cập nhật configuration baseline; giữ nguyên yêu cầu nếu chưa đổi. |

Phân loại đúng giúp tránh biến mọi lỗi triển khai thành yêu cầu tính phí, hoặc ngược lại coi một thay đổi nghiệp vụ mới là lỗi miễn phí.

## 10. Phân tích tác động trước khi thay đổi

Không chỉ sửa tài liệu được nêu trong CR. Cần truy theo các phụ thuộc:

| Miền tác động | Câu hỏi phải trả lời |
|---|---|
| Scope/WBS | Có thêm đầu ra, đơn vị, phân hệ, tích hợp hoặc công việc không? Có đầu việc nào phải bỏ? |
| Quy trình | Luồng, vai trò, trạng thái, ngoại lệ và quyền quyết định thay đổi thế nào? |
| Dữ liệu | Có trường mới, khóa mới, nguồn chuẩn mới, chuyển đổi lại hoặc thay đổi dữ liệu lịch sử không? |
| Tích hợp | API/schema, mapping, lịch đồng bộ, retry, chống trùng và đối soát có thay đổi không? |
| Phân quyền/kiểm soát | Có quyền mới, xung đột SoD, dữ liệu liên pháp nhân hoặc yêu cầu log không? |
| Báo cáo/kế toán | Tài khoản, số dư, KPI, ngày hiệu lực và báo cáo pháp định bị ảnh hưởng không? |
| Kiểm thử | Test case, dữ liệu, môi trường, regression và UAT có cần chạy lại không? |
| Lịch trình/nguồn lực | Có phụ thuộc, đường găng, đào tạo hoặc ca cutover bị ảnh hưởng không? |
| Chi phí/hợp đồng | Phí license, tư vấn, add-on, hạ tầng, hỗ trợ hoặc nghĩa vụ nhà cung cấp thay đổi không? |
| Vận hành | SOP, hướng dẫn, monitoring, SLA, hypercare và bàn giao BAU cần sửa gì? |

### 10.1. Ví dụ CR: bổ sung trường “mã hợp đồng” trên PO

Sau khi Requirements Baseline v1.0 được duyệt, pháp nhân đề nghị thêm trường **mã hợp đồng** bắt buộc trên PO để đối chiếu với hệ thống quản lý hợp đồng.

Phân tích cần thực hiện:

1. **Phạm vi:** trường này áp dụng cho tất cả PO hay chỉ nhóm mua theo hợp đồng? Có thêm đầu ra tích hợp không?
2. **Nghiệp vụ:** ai tạo mã, ai xác nhận, xử lý PO không có hợp đồng và trường hợp hợp đồng khung?
3. **Dữ liệu:** mã do hệ thống nào cấp, định dạng/khóa, tính duy nhất và lịch sử thay đổi.
4. **Tích hợp:** có cần API tra cứu hợp đồng hoặc gửi mã sang hệ thống khác?
5. **Quyền:** người nào được sửa mã sau khi PO duyệt? Có cần lưu lịch sử?
6. **Kiểm thử:** tạo PO hợp lệ, thiếu mã trong trường hợp bắt buộc, mã không tồn tại, sửa sau duyệt và gửi tích hợp.
7. **Chi phí/lịch:** công cấu hình, mapping, dữ liệu cũ, test và đào tạo.

Nếu CR được duyệt, cập nhật yêu cầu từ version 1.0 sang version mới, sửa thiết kế, configuration workbook, RTM, test plan và tài liệu đào tạo; phát hành phiên bản mới với ngày hiệu lực. Không chỉ thêm một cột vào màn hình rồi coi yêu cầu đã hoàn tất.

## 11. Thiết lập và quản lý các mốc baseline

Không nhất thiết tất cả baseline phải được ký cùng một ngày. Nên xác định cổng chốt phù hợp với mức trưởng thành của từng nội dung.

| Mốc dự án | Baseline cần thiết | Điều kiện trước khi chốt |
|---|---|---|
| Kết thúc khởi động | Scope và WBS cấp dự án; lịch trình/chi phí ban đầu theo thẩm quyền. | Mục tiêu, đơn vị, phạm vi, loại trừ, đầu ra và giả định đã rõ. |
| Kết thúc khảo sát/fit–gap | Requirements Baseline và Process/Design Baseline cho phạm vi đã thiết kế. | Yêu cầu được ưu tiên, chủ sở hữu xác nhận, gap có quyết định. |
| Trước cấu hình diện rộng | Functional/Configuration Baseline cho wave hoặc phân hệ. | Thiết kế to-be, vai trò, dữ liệu, giao diện và tiêu chí test được duyệt. |
| Trước SIT/UAT | Test Baseline và dữ liệu/môi trường test. | Test case truy về yêu cầu, dữ liệu có kiểm soát, expected result được chấp nhận. |
| Trước cutover | Cutover Baseline và runbook. | Thứ tự, trách nhiệm, mốc khóa dữ liệu, đối soát, rollback/contingency đã diễn tập. |
| Trước nghiệm thu | Acceptance Baseline và bộ bằng chứng. | Tiêu chí đạt, defect còn mở, ngoại lệ, sign-off và bàn giao đã rõ. |

Với triển khai nhiều wave, có **baseline chương trình/toàn tập đoàn** và baseline riêng cho từng pháp nhân/wave. Không tự động sao chép ngày hiệu lực, cấu hình thuế, tài khoản, dữ liệu hoặc quyền của wave trước sang wave sau.

## 12. Quản lý phiên bản cấu hình và môi trường ERP

Tài liệu không phải đối tượng duy nhất cần kiểm soát. Cấu hình ERP và môi trường chạy cũng phải được định danh:

- Mã môi trường: DEV, SIT, UAT, PRE-PROD, PROD; chủ sở hữu và mục đích.
- Phiên bản ứng dụng ERP, edition/gói, build/patch và framework liên quan.
- Phiên bản module/add-on, localization và thành phần tùy biến.
- Bộ tham số cấu hình, workflow, quyền, tài khoản, thuế, kho và mẫu chứng từ.
- Phiên bản schema/API, endpoint theo môi trường và mapping.
- Ngày triển khai thay đổi, người thực hiện, CR/defect và kết quả kiểm tra.
- Snapshot/backup và cách khôi phục trước khi áp dụng thay đổi có rủi ro.

**Configuration baseline** nên có manifest hoặc bản xuất cấu hình được bảo vệ và có thể so sánh. Không phải hệ thống nào cũng xuất toàn bộ cấu hình thành một tệp; nếu cần lưu thủ công, phải xác định phần nào không thể trích xuất và ai xác nhận. Không lưu bí mật truy cập trong manifest.

### 12.1. So sánh cấu hình giữa môi trường

Trước khi chuyển cấu hình từ SIT sang UAT hoặc production:

1. Xác nhận phiên bản ứng dụng và add-on tương thích.
2. So sánh thay đổi với baseline đã duyệt.
3. Kiểm tra tham số phụ thuộc môi trường, URL, tài khoản dịch vụ và quyền.
4. Xác nhận CR/defect đã được phê duyệt và test tương ứng đã đạt.
5. Sao lưu/snapshot theo quy trình, triển khai và kiểm tra smoke/regression.
6. Lưu kết quả, người thực hiện, thời điểm và phương án hoàn nguyên.

Không dùng dữ liệu production nhạy cảm để làm môi trường UAT nếu chưa có phê duyệt, phân quyền và biện pháp bảo vệ phù hợp.

## 13. Kiểm soát tài liệu ở các mốc UAT, cutover và nghiệm thu

### 13.1. Trước UAT

- Dùng requirements/design baseline có hiệu lực.
- Test case có version, expected result, dữ liệu và vai trò.
- Ghi rõ phiên bản ERP, cấu hình và môi trường đang kiểm thử.
- Mọi yêu cầu thay đổi trong UAT được ghi CR; mọi sai khác so baseline được ghi defect.
- Không thay expected result để hợp thức hóa kết quả sai khi chưa có phê duyệt thay đổi yêu cầu.

### 13.2. Trước cutover

- Runbook và cutover checklist có version được duyệt.
- Data migration mapping, danh sách đối tượng, snapshot, delta và đối soát đúng baseline.
- Danh sách quyền, người trực, lịch khóa/mở hệ thống và kênh leo thang được phát hành.
- Các CR được phê duyệt đã triển khai và kiểm tra; CR chưa duyệt không được âm thầm đưa vào production.
- Bản cũ được đánh dấu superseded và các đội cutover truy cập được đúng bản hiện hành.

### 13.3. Khi nghiệm thu

Bộ hồ sơ cần thể hiện:

- Scope/requirements/design baseline và các thay đổi đã phê duyệt.
- Test plan, test case, test result, defect và biên bản chấp nhận ngoại lệ.
- Bằng chứng dữ liệu, tích hợp, phân quyền, báo cáo và đối soát.
- Cấu hình/phiên bản thực tế production và danh sách khác biệt so với baseline.
- Tài liệu vận hành, hướng dẫn người dùng, hợp đồng hỗ trợ và biên bản bàn giao.
- Chữ ký đúng thẩm quyền, ngày hiệu lực và phạm vi nghiệm thu.

Nghiệm thu không có nghĩa mọi defect đều phải bằng 0 trong mọi dự án; nhưng defect còn mở phải được phân loại, đánh giá tác động, có kế hoạch/owner/hạn và được chấp nhận đúng thẩm quyền. Lỗi chặn giao dịch trọng yếu hoặc kiểm soát bắt buộc không thể được bỏ qua chỉ vì lịch go-live.

## 14. Vai trò và trách nhiệm quản lý baseline/tài liệu

| Vai trò | Trách nhiệm |
|---|---|
| **Sponsor/Steering Committee** | Phê duyệt thay đổi phạm vi, ngân sách hoặc rủi ro vượt thẩm quyền dự án. |
| **Project Manager/PMO** | Quản lý baseline cấp dự án, CR, phụ thuộc, lịch, chi phí và quyết định. |
| **Process Owner** | Xác nhận yêu cầu, quy trình, quy tắc và tiêu chí nghiệp vụ. |
| **Business Analyst/Design Lead** | Soạn yêu cầu, thiết kế, RTM, cập nhật tài liệu và phân tích tác động. |
| **Solution Architect/Technical Lead** | Quản lý thiết kế giải pháp, cấu hình, phiên bản kỹ thuật và phụ thuộc. |
| **Data Owner/Integration Owner** | Xác nhận dữ liệu, mapping, giao diện, đối soát và thay đổi liên quan. |
| **Security/Compliance/Finance** | Phê duyệt chuyên môn về quyền, kiểm soát, tuân thủ, kế toán theo thẩm quyền. |
| **Document Controller** | Kiểm tra mã, metadata, version, trạng thái, phát hành, lưu trữ và bản hết hiệu lực. |
| **QA/UAT Lead** | Liên kết baseline với test, kiểm soát kết quả và xác minh thay đổi. |
| **Configuration/Release Manager** | Kiểm soát cấu hình, gói triển khai, môi trường, phát hành và hoàn nguyên. |

Một người có thể kiêm nhiều vai trò ở dự án nhỏ, nhưng cần tách **quyền soạn, quyền xác nhận chuyên môn, quyền phê duyệt và quyền phát hành** theo rủi ro và chính sách. Document Controller kiểm tra tính đầy đủ của hồ sơ, không tự thay process owner quyết định nội dung nghiệp vụ.

## 15. Các chỉ số theo dõi chất lượng kiểm soát yêu cầu và tài liệu

| Chỉ số | Cách tính gợi ý | Ý nghĩa |
|---|---|---|
| Yêu cầu có owner | Yêu cầu có chủ sở hữu / tổng yêu cầu trong baseline. | Đánh giá khả năng chịu trách nhiệm. |
| Yêu cầu có tiêu chí chấp nhận | Yêu cầu có acceptance criteria rõ / tổng yêu cầu cần kiểm thử. | Đo mức sẵn sàng cho thiết kế và UAT. |
| Độ bao phủ RTM | Yêu cầu có liên kết thiết kế và test / tổng yêu cầu baseline. | Phát hiện yêu cầu bị bỏ sót. |
| Tỷ lệ tài liệu đúng phiên bản | Tài liệu được nhóm sử dụng đúng bản Released / số tài liệu được kiểm tra. | Phát hiện rủi ro dùng bản cũ. |
| CR tồn đọng theo tuổi | Số CR mở theo nhóm ngày và mức ưu tiên. | Tìm điểm nghẽn phê duyệt. |
| Thời gian xử lý CR | Từ lúc tiếp nhận đến quyết định hoặc đóng. | Theo dõi tốc độ kiểm soát thay đổi. |
| Thay đổi sau baseline | Số CR được duyệt theo domain/wave và tác động. | Nhìn xu hướng thay đổi phạm vi, không dùng để quy lỗi đơn giản. |
| Tỷ lệ tài liệu thiếu phê duyệt | Tài liệu Released thiếu phê duyệt đúng thẩm quyền / tổng tài liệu Released được kiểm tra. | Phát hiện lỗ hổng quản trị tài liệu. |

Chỉ số cần có **mẫu số, phạm vi, kỳ đo và nguồn dữ liệu**. Không đặt mục tiêu “CR càng ít càng tốt” nếu dự án có thay đổi pháp lý hoặc phát hiện mới hợp lệ; mục tiêu là quyết định minh bạch, kịp thời và có kiểm soát.

## 16. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ chốt một tài liệu phạm vi cấp cao | Đầu ra, loại trừ và tiêu chí nghiệm thu mơ hồ. | Kết hợp scope statement, WBS, dictionary và RTM. |
| Yêu cầu không có ID/owner | Khó truy vết, trùng lặp và không biết ai quyết định. | Mã duy nhất, nguồn, chủ và trạng thái. |
| Gọi bản mới nhất là bản chính thức | Nhầm bản nháp với bản đã duyệt. | Quản lý version **và** trạng thái Approved/Released. |
| Gửi tài liệu qua email nhưng không cập nhật kho chính thức | Nhiều bản “final” khác nhau. | Một nguồn chính thức, thông báo phát hành và đánh dấu superseded. |
| Sửa baseline trực tiếp | Không có dấu vết thay đổi, tác động hoặc phê duyệt. | CR, impact assessment, version mới và release note. |
| Coi mọi yêu cầu phát sinh là defect | Phát sinh ngoài phạm vi không được đánh giá chi phí. | Phân biệt CR, defect và correction. |
| Chỉ truy vết từ yêu cầu sang test, không truy ngược | Có cấu hình/test không có căn cứ hoặc ngoài phạm vi. | RTM hai chiều và rà soát orphan items. |
| Không cập nhật test khi thay yêu cầu | UAT kiểm tra tiêu chí cũ. | Mỗi CR phải đánh giá test, dữ liệu và regression. |
| Baseline cấu hình không có phiên bản ERP/add-on | Không tái lập được kết quả, lỗi sau nâng cấp. | Manifest, release record, change log và snapshot. |
| Không phát hành bản mới cho đội vận hành | Nhóm vận hành dùng SOP hoặc runbook lỗi thời. | Phân phối có kiểm soát và xác nhận tiếp nhận. |

## 17. Bài tập áp dụng

Một doanh nghiệp triển khai ERP cho mua hàng, kho và kế toán. Dự án đã phê duyệt:

- **Scope Baseline v1.0:** pháp nhân A, kho K01; quy trình PO–nhận hàng–hóa đơn; tích hợp nhà cung cấp và dữ liệu danh mục.
- **Requirements Baseline v1.0:** yêu cầu REQ-INV-004 quy định phiếu nhận hợp lệ mới làm tăng tồn; REQ-AP-006 quy định hóa đơn phải đối chiếu với số lượng đã nhận theo dung sai được duyệt.
- **Design Baseline v1.0:** người tạo PO không tự phê duyệt giao dịch thuộc diện phải duyệt; kho xác nhận số lượng nhận; kế toán kiểm tra PO–GR–Invoice.
- **UAT Plan v1.0:** test case TC-GR-004 và TC-AP-006 được liên kết với hai yêu cầu trên.

Trong UAT, trưởng kho đề nghị thêm trường **mã hợp đồng** bắt buộc trên PO để đối chiếu hệ thống quản lý hợp đồng. Cùng lúc, tester phát hiện cấu hình hiện tại cho phép người tạo PO tự phê duyệt, trái với Design Baseline v1.0. Một nhân viên khác sửa file quy trình đã ký, đổi ngưỡng dung sai hóa đơn từ 0 thành 2 chiếc, rồi gửi qua email với tên **Final_v2**.

**Yêu cầu:**

1. Phân loại ba sự kiện: thêm mã hợp đồng, lỗi tự phê duyệt, sửa dung sai trong file quy trình. Sự kiện nào là CR, defect hoặc thay đổi tài liệu chưa hợp lệ?
2. Với yêu cầu mã hợp đồng, liệt kê các baseline/tài liệu và test case cần đánh giá tác động.
3. Với lỗi tự phê duyệt, giải thích vì sao không nên coi đó là thay đổi phạm vi tính phí ngay từ đầu.
4. File Final_v2 có được dùng làm căn cứ cấu hình/UAT không? Cần làm gì để xác định bản có hiệu lực?
5. Đề xuất metadata và lịch sử phiên bản cho bản cập nhật sau khi thay đổi dung sai được phê duyệt đúng thẩm quyền.
6. Lập một dòng RTM cho yêu cầu mã hợp đồng, từ nguồn đến bằng chứng nghiệm thu.

### Gợi ý tự đối chiếu

| Sự kiện | Phân loại | Cách xử lý |
|---|---|---|
| Bổ sung mã hợp đồng | **CR** vì chưa nằm trong baseline. | Phân tích phạm vi, nguồn mã, tính bắt buộc, API, dữ liệu, quyền sửa, báo cáo, chi phí và test; xin duyệt trước khi cập nhật baseline. |
| Người tạo tự phê duyệt trái thiết kế | **Defect** so với Design Baseline v1.0. | Sửa cấu hình để đạt yêu cầu đã duyệt, kiểm thử lại TC-GR/PO liên quan và ghi bằng chứng. |
| Tự sửa dung sai 0 thành 2 trong file đã ký | **Thay đổi tài liệu không hợp lệ/chưa được duyệt**; nếu đề xuất đổi nghiệp vụ thì phải mở CR. | Không dùng file email làm căn cứ. Khôi phục bản controlled hoặc tạo CR, phân tích kế toán/kiểm soát và xin phê duyệt. |

Với mã hợp đồng, ít nhất phải xem Scope/WBS (có thêm tích hợp hay không), Requirements Baseline, Process/Design Baseline, Data/Integration Design, Configuration Baseline, RTM, UAT Plan, đào tạo và lịch/chi phí. Test có thể gồm PO có mã hợp đồng hợp lệ, thiếu mã trong trường hợp bắt buộc, mã không tồn tại, sửa sau duyệt và dữ liệu gửi sang hệ thống hợp đồng.

Lỗi tự phê duyệt đã vi phạm thiết kế được duyệt nên trước tiên là **defect cần sửa để đạt baseline**, không phải yêu cầu mới. Nếu chủ nghiệp vụ muốn thay chính sách để cho phép tự duyệt, đó mới là CR riêng và cần đánh giá SoD.

File Final_v2 không có trạng thái, người duyệt và lịch sử kiểm soát nên **không phải bản chính thức** chỉ vì tên file có chữ Final. Phải kiểm tra Document ID, version, chữ ký/phê duyệt, kho controlled và trạng thái Released; nếu không tồn tại bản được duyệt, chuyển cấp Document Controller/PM để xác minh, không tự chọn file mới nhất.

Nếu thay đổi dung sai được duyệt, ví dụ:

| Trường | Giá trị minh họa |
|---|---|
| Document ID | ERP01-P2P-BPD-001 |
| Version cũ | 1.0 – Released |
| Version mới | 2.0 – Released nếu thay đổi quy tắc trọng yếu theo quy ước dự án |
| CR | CR-ERP-014 |
| Nội dung | Dung sai hóa đơn thay từ 0 sang 2 chiếc trong phạm vi được phê duyệt |
| Ngày hiệu lực | Ngày ghi trong quyết định phê duyệt |
| Approver | Process owner và kế toán/kiểm soát theo thẩm quyền |
| Tài liệu liên quan | Requirements, design, configuration, RTM, UAT, hướng dẫn |
| Trạng thái bản cũ | Superseded, lưu lịch sử |

Ví dụ RTM cho mã hợp đồng:

| Nguồn | Requirement ID | Design/Config | Test | Nghiệm thu |
|---|---|---|---|---|
| CR được duyệt từ yêu cầu đối chiếu hợp đồng | REQ-P2P-018 | BR-P2P-018; trường PO và mapping với hệ thống hợp đồng | TC-P2P-018A: mã hợp lệ; TC-P2P-018B: thiếu/sai mã; TC-P2P-018C: sửa sau duyệt | Kết quả test, log giao diện, xác nhận process owner và chủ hệ thống hợp đồng |

## 18. Checklist chốt baseline và quản lý phiên bản

- [ ] Scope Statement có mục tiêu, pháp nhân, địa điểm, quy trình, đầu ra, loại trừ, giả định và tiêu chí nghiệm thu chưa?
- [ ] WBS và WBS Dictionary phân rã đủ công việc cấu hình, tích hợp, dữ liệu, UAT, đào tạo, cutover và bàn giao chưa?
- [ ] Mỗi yêu cầu có ID, nguồn, owner, phạm vi, ưu tiên và tiêu chí chấp nhận đo được chưa?
- [ ] Design/Process Baseline có luồng chính, ngoại lệ, vai trò, dữ liệu, tích hợp, báo cáo và kiểm soát chưa?
- [ ] Configuration Baseline ghi phiên bản ERP, edition/gói, add-on, tham số, môi trường và thay đổi chưa?
- [ ] Từng tài liệu có Document ID, version, trạng thái, owner, reviewer, approver và ngày hiệu lực chưa?
- [ ] Đã công bố một kho bản chính thức, quyền sửa/đọc, cách phát hành và đánh dấu superseded chưa?
- [ ] RTM liên kết hai chiều từ scope/requirement đến design/config/test/result/acceptance chưa?
- [ ] CR có đánh giá tác động phạm vi, lịch, chi phí, dữ liệu, tích hợp, quyền, kiểm thử và vận hành chưa?
- [ ] Defect được phân biệt với CR và correction tài liệu chưa?
- [ ] Mọi bản cập nhật sau phê duyệt đã có người duyệt, lịch sử sửa đổi, release note và thông báo chưa?
- [ ] Trước UAT, cutover và nghiệm thu, các nhóm đã xác nhận dùng đúng baseline và phiên bản có hiệu lực chưa?

**Đầu ra cần đạt:** một bộ baseline có chủ sở hữu và phê duyệt, quy tắc mã/phiên bản/trạng thái tài liệu, kho bản chính thức, ma trận truy vết và quy trình CR. Khi dự án kiểm soát được **nội dung nào đã cam kết, bản nào đang có hiệu lực và ai có quyền thay đổi**, các nhóm ERP có thể cấu hình, di chuyển dữ liệu, kiểm thử, chuyển đổi và nghiệm thu trên cùng một căn cứ có thể kiểm chứng.
