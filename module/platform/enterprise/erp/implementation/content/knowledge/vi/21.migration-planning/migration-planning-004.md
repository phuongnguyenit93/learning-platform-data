# Quy trình extract, transform, validate và load

## 1. Vai trò của ETL/ELT trong migration ERP

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Di chuyển dữ liệu (*data migration*) là quá trình đưa dữ liệu cần thiết từ hệ thống nguồn, tệp hoặc kho dữ liệu hiện tại sang cấu trúc và quy tắc của ERP đích, đồng thời bảo đảm dữ liệu sau chuyển đổi có thể dùng cho giao dịch và báo cáo.

ETL là viết tắt của:

- **Extract – trích xuất:** lấy dữ liệu từ nguồn theo phạm vi, thời điểm và phương pháp đã xác định.
- **Transform – chuyển đổi:** làm sạch, chuẩn hóa, ánh xạ và chuyển dữ liệu sang cấu trúc, định nghĩa và quy tắc của hệ thống đích.
- **Load – nạp:** ghi dữ liệu đã được kiểm tra vào ERP đích theo đúng thứ tự, cơ chế và trạng thái kiểm soát.

Trong thực tế, bước **Validate – xác thực/kiểm tra** cần được xem là hoạt động xuyên suốt, trước và sau khi nạp. Một số nhóm dùng tên ETLV hoặc ETL có validation; mục tiêu là làm rõ các cổng kiểm tra thay vì phụ thuộc tên gọi.

**ELT (Extract, Load, Transform)** là cách tiếp cận khác: dữ liệu được trích xuất và nạp vào vùng đích trung gian trước, sau đó chuyển đổi tại nền tảng đích. ETL hay ELT phù hợp tùy kiến trúc, công cụ, yêu cầu bảo mật, năng lực xử lý và cơ chế kiểm soát. Không nên mặc định một phương pháp luôn tốt hơn phương pháp còn lại.

Một quy trình migration ERP phải chứng minh được:

1. Dữ liệu nào được chuyển, từ nguồn nào, cho pháp nhân/đơn vị và thời điểm nào.
2. Dữ liệu nguồn có đủ chất lượng và có chủ sở hữu nghiệp vụ xác nhận hay không.
3. Mỗi trường được ánh xạ, chuyển đổi và xử lý ngoại lệ theo quy tắc nào.
4. Dữ liệu đích được nạp đầy đủ, chính xác, không trùng và đúng quan hệ hay không.
5. Số lượng, số dư, số lượng tồn kho và các tổng kiểm soát có đối soát được không.
6. Ai ký xác nhận, bằng chứng nào được lưu và điều kiện nào cho phép cutover.

**Nguyên tắc:** Không coi một lần chạy job thành công là migration thành công. Thành công phải được chứng minh bằng dữ liệu đúng ý nghĩa nghiệp vụ, đối soát đạt tiêu chí, ngoại lệ được quản lý và người có thẩm quyền xác nhận.

## 2. Xác định phạm vi và chiến lược migration trước khi trích xuất

### 2.1. Chọn dữ liệu cần chuyển

Không phải toàn bộ dữ liệu lịch sử trong hệ thống cũ đều cần đưa vào ERP mới. Phạm vi thường được chia thành:

| Nhóm dữ liệu | Ví dụ | Cách xử lý thường gặp |
|---|---|---|
| **Master data** | Khách hàng, nhà cung cấp, vật tư, tài khoản, đơn vị tổ chức. | Chuyển bản ghi đang hoạt động và các bản ghi lịch sử cần thiết cho giao dịch/tra cứu. |
| **Open transactional data** | Đơn mua chưa nhận đủ, đơn bán chưa giao, hóa đơn chưa thanh toán, lệnh sản xuất đang mở. | Chuyển trạng thái còn hiệu lực để tiếp tục xử lý trong ERP mới. |
| **Opening balances** | Số dư tài khoản, công nợ, tồn kho, tài sản và số dư đầu kỳ. | Chuyển theo ngày chốt, đối soát với sổ và báo cáo nguồn. |
| **Historical transactions** | Hóa đơn, đơn hàng, phiếu kho đã hoàn tất các năm trước. | Chuyển chọn lọc nếu cần tra cứu, phân tích, kiểm toán hoặc đáp ứng lưu trữ. |
| **Reference/configuration data** | Tiền tệ, đơn vị đo, mã thuế, điều khoản thanh toán, danh mục trạng thái. | Chuẩn hóa và cấu hình theo thiết kế ERP đích; xác định dữ liệu nào thực sự phải tải. |
| **Attachments/documents** | Hợp đồng, chứng từ scan, tài liệu kỹ thuật. | Chuyển vào kho tài liệu hoặc hệ thống lưu trữ phù hợp, giữ liên kết với đối tượng ERP nếu cần. |

Phạm vi cần nêu rõ ngày bắt đầu/kết thúc, pháp nhân, đơn vị, phân hệ, loại giao dịch, trạng thái, kỳ lịch sử và quy tắc loại trừ. Ví dụ, một đơn bán đã hoàn tất có thể chỉ cần lưu ở kho dữ liệu lịch sử; đơn còn giao dở phải được chuyển đủ số lượng đã giao, số lượng còn lại và liên kết chứng từ.

### 2.2. Phân biệt dữ liệu nguồn và dữ liệu đích

Hệ thống nguồn có thể dùng một mã hoặc định nghĩa khác ERP đích. Cần lập danh mục:

- Hệ thống nguồn và chủ sở hữu.
- Bảng/tệp/API, khóa định danh và cấu trúc.
- Người giải thích dữ liệu và thời điểm trích xuất.
- Hệ thống đích, đối tượng ERP và trường nhận dữ liệu.
- Quy tắc mapping, chuyển đổi, default và loại trừ.
- Quy tắc đối soát và người xác nhận.

Một miền dữ liệu có thể có nhiều nguồn. Ví dụ CRM quản lý tên/địa chỉ khách hàng, ERP cũ quản lý công nợ và hệ thống tín dụng quản lý hạn mức. Phải xác định nguồn chuẩn theo từng thuộc tính và quy tắc giải quyết xung đột; không tùy tiện chọn một tệp mới nhất làm nguồn đúng.

### 2.3. Chọn cách chuyển dữ liệu

| Chiến lược | Đặc điểm | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|---|
| **Big bang** | Chuyển toàn bộ phạm vi trong một cửa sổ cutover. | Phạm vi đủ gọn, dữ liệu và quy trình đã sẵn sàng, có cửa sổ dừng phù hợp. | Tải lớn, thời gian chuyển đổi, rollback và phương án vận hành dự phòng. |
| **Phased migration** | Chuyển theo miền, phân hệ, địa điểm hoặc nhóm pháp nhân. | Có thể cô lập phạm vi và quản lý giao dịch liên quan giữa các đợt. | Dữ liệu dùng chung, giao dịch xuyên đơn vị và đồng bộ giữa hệ cũ/hệ mới. |
| **Wave rollout** | Chuyển theo các wave đơn vị hoặc địa lý. | Doanh nghiệp nhiều pháp nhân/chi nhánh. | Template, dữ liệu chuẩn, nguồn lực, bài học và điều kiện wave exit. |
| **Historical archive** | Giữ dữ liệu cũ trong kho tra cứu riêng thay vì nạp toàn bộ vào ERP. | Dữ liệu lịch sử ít giao dịch nhưng cần tra cứu/kiểm toán. | Quyền truy cập, thời hạn lưu, tính toàn vẹn và liên kết hồ sơ. |

Chiến lược phải tính đến giao dịch liên pháp nhân, dữ liệu dùng chung, kỳ đóng sổ, hệ thống tích hợp, nghĩa vụ lưu trữ và khả năng đối soát. Không chia migration theo phòng ban một cách cơ học nếu giao dịch đầu cuối đi qua nhiều đơn vị.

## 3. Thiết kế quy trình và các cổng kiểm soát

### 3.1. Luồng tổng thể

~~~~mermaid
flowchart TD
    A[Chốt scope, nguồn và ngày chốt] --> B[Extract snapshot / delta]
    B --> C[Stage và kiểm tra nguồn]
    C --> D[Profile, cleanse và map]
    D --> E[Transform]
    E --> F[Validate trước load]
    F --> G{Đạt điều kiện?}
    G -- Không --> H[Quarantine, sửa nguồn/rule và chạy lại]
    H --> D
    G -- Có --> I[Load theo thứ tự phụ thuộc]
    I --> J[Validate sau load]
    J --> K[Reconcile nguồn - staging - đích]
    K --> L{Owner xác nhận?}
    L -- Không --> M[Phân tích chênh lệch và xử lý]
    M --> D
    L -- Có --> N[Sign-off và sẵn sàng cutover]
~~~~

### 3.2. Các cổng kiểm soát

| Cổng | Điều kiện cần chứng minh | Người xác nhận điển hình |
|---|---|---|
| **Scope/source approval** | Phạm vi, nguồn chuẩn, ngày chốt và quy tắc loại trừ được duyệt. | Data owner, process owner, PMO. |
| **Extract readiness** | Truy cập, snapshot, query, log, bảo mật và tính nhất quán nguồn sẵn sàng. | Source owner, data lead, IT. |
| **Transform approval** | Mapping, cleansing, default, quy tắc chuyển đổi và ngoại lệ được duyệt. | Data owner/steward, functional lead. |
| **Pre-load validation** | Dữ liệu đúng cấu trúc, miền giá trị, quan hệ và rule bắt buộc. | Data steward, migration lead. |
| **Load completion** | Job hoàn tất, lỗi được phân loại, không có tải trùng ngoài kiểm soát. | Migration/technical lead. |
| **Post-load validation** | Bản ghi đích, quan hệ và kết quả nghiệp vụ đúng. | Data owner, key user, QA. |
| **Reconciliation/sign-off** | Count/value/control totals khớp hoặc sai lệch có giải trình và phê duyệt. | Finance, data owner, process owner. |
| **Cutover approval** | Dữ liệu, nguồn lực, kế hoạch delta, rollback và vận hành sẵn sàng. | Program sponsor/steering committee theo thẩm quyền. |

Các cổng có thể lặp lại ở từng mock migration. Không đợi đến lần tải cuối mới phát hiện mapping hoặc quy tắc dữ liệu chưa được phê duyệt.

## 4. Extract – trích xuất dữ liệu nguồn

### 4.1. Chuẩn bị extraction specification

Mỗi tập dữ liệu cần có đặc tả trích xuất:

| Thành phần | Nội dung |
|---|---|
| Dataset ID | Mã duy nhất và tên miền dữ liệu. |
| Source system/object | Hệ thống, bảng, view, API, tệp hoặc báo cáo nguồn. |
| Scope/filter | Pháp nhân, trạng thái, ngày, loại bản ghi và điều kiện lấy. |
| Field list | Trường lấy, kiểu dữ liệu, độ dài, ý nghĩa và khóa. |
| Extraction mode | Full extract, incremental/delta, CDC hoặc snapshot. |
| Cut-off/timezone | Thời điểm chốt, múi giờ và quy tắc xử lý giao dịch phát sinh quanh mốc. |
| Owner/contact | Source owner, data owner, steward và người hỗ trợ kỹ thuật. |
| Security | Quyền truy cập, mã hóa, vị trí staging, người được phép nhận tệp. |
| Control totals | Số bản ghi, tổng số lượng/giá trị, min/max, checksum hoặc chỉ số phù hợp. |
| Output/version | Tên tệp, định dạng, encoding, schema version và dấu thời gian. |

Đặc tả phải được duyệt trước khi chạy. Tránh các truy vấn hoặc tệp trích xuất thủ công không có filter và không ghi lại điều kiện, vì kết quả khó tái lập.

### 4.2. Chọn phương pháp full, delta hoặc CDC

- **Full extract:** lấy toàn bộ bản ghi trong phạm vi mỗi lần chạy. Phù hợp tập dữ liệu vừa phải, cần snapshot đầy đủ hoặc hệ thống nguồn không hỗ trợ delta tin cậy.
- **Incremental/delta extract:** lấy bản ghi tạo mới/thay đổi kể từ mốc lần trước dựa trên timestamp, sequence hoặc cột thay đổi. Cần xử lý cập nhật đến muộn, xóa và thay đổi nhiều lần.
- **Change Data Capture (CDC):** ghi nhận sự kiện thay đổi từ log hoặc cơ chế của nền tảng. Phù hợp khi cần đồng bộ thay đổi liên tục hoặc giảm tải truy vấn, nhưng đòi hỏi quản lý thứ tự, checkpoint và khả năng phục hồi.

Delta không chỉ là lọc theo ngày cập nhật nếu nguồn có thể cập nhật ngược thời gian, đồng hồ lệch, transaction chưa commit hoặc xóa vật lý. Cần xác định watermark, khoảng overlap, cách phát hiện delete và cách đối soát tổng cuối.

### 4.3. Bảo đảm tính nhất quán của snapshot

Với dữ liệu liên quan, trích xuất ở các thời điểm khác nhau có thể tạo trạng thái không nhất quán. Ví dụ đơn mua được trích trước khi cập nhật trạng thái nhận hàng, còn phiếu nhận hàng được trích sau đó. Khi ghép hai tập dữ liệu, số lượng còn mở có thể sai.

Cần chọn một trong các cách phù hợp:

- Snapshot nhất quán theo transaction/database snapshot nếu nền tảng hỗ trợ.
- Cut-off có khóa thay đổi hoặc cửa sổ dừng giao dịch.
- Trích xuất theo sequence/checkpoint chung và tái xử lý giao dịch phát sinh.
- Full snapshot ban đầu, sau đó delta theo mốc có thể kiểm chứng.

Đối với cutover, phải xác định rõ giao dịch nào thuộc hệ thống cũ, giao dịch nào thuộc ERP mới và cách xử lý giao dịch đang chạy tại thời điểm chuyển đổi.

### 4.4. Kiểm tra tệp sau extract

Trước khi transform, kiểm tra:

- Tệp được tạo đủ, không rỗng bất thường và đúng định dạng/encoding.
- Số dòng, số cột, header, schema và kiểu dữ liệu phù hợp.
- Khóa chính không bị thiếu hoặc trùng ngoài dự kiến.
- Ngày giờ, tiền tệ, dấu thập phân, ký tự tiếng Việt và null được biểu diễn nhất quán.
- Tổng kiểm soát và checksum nếu có được lưu.
- Tệp không bị chỉnh sửa ngoài quy trình và được lưu ở vị trí bảo mật.

Checksum giúp phát hiện tệp thay đổi ngoài dự kiến, nhưng không chứng minh nội dung đúng nghiệp vụ. Cần kết hợp đối soát và xác nhận của owner.

## 5. Stage và profiling – chuẩn bị dữ liệu trước chuyển đổi

### 5.1. Vùng staging

Staging là vùng trung gian lưu bản trích xuất và các phiên bản xử lý. Nên tách:

1. **Raw zone:** bản trích xuất nguyên trạng, chỉ đọc, có metadata và dấu thời gian.
2. **Working/cleansing zone:** bản sao để kiểm tra, chuẩn hóa, loại trùng và xử lý lỗi.
3. **Transformed zone:** dữ liệu đã mapping theo cấu trúc ERP đích.
4. **Load-ready zone:** dữ liệu đã qua validation và được phép nạp.
5. **Reject/quarantine zone:** bản ghi không đạt hoặc cần owner quyết định.

Không sửa trực tiếp raw extract. Giữ bản gốc giúp tái lập quy trình, điều tra sai lệch và chạy lại sau khi sửa rule.

### 5.2. Data profiling

Profiling giúp hiểu chất lượng và đặc điểm dữ liệu trước khi viết rule transform. Các kiểm tra phổ biến:

- **Completeness:** tỷ lệ trường bắt buộc có giá trị.
- **Validity:** giá trị đúng định dạng, kiểu, miền và danh mục hợp lệ.
- **Uniqueness:** khóa và tổ hợp thuộc tính có bị trùng không.
- **Consistency:** dữ liệu có nhất quán giữa các trường/hệ thống không.
- **Accuracy:** giá trị có khớp nguồn đáng tin cậy hoặc thực tế đã xác minh không.
- **Timeliness:** dữ liệu có đủ mới tại thời điểm sử dụng không.
- **Referential integrity:** khóa tham chiếu có tồn tại và hợp lệ không.

Profiling cần có phạm vi, mẫu số, thời điểm và phân nhóm theo pháp nhân/loại bản ghi. Tỷ lệ đầy đủ cao không bảo đảm chính xác; ví dụ trường mã số thuế có thể đủ 100% nhưng vẫn sai giá trị.

### 5.3. Phân loại lỗi và cách xử lý

| Loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Thiếu trường bắt buộc | Nhà cung cấp thiếu tên pháp lý hoặc vật tư thiếu đơn vị cơ sở. | Trả về source owner bổ sung; không tự đặt giá trị giả. |
| Sai định dạng | Ngày theo định dạng không nhận diện, số tiền có dấu phân cách không thống nhất. | Chuẩn hóa theo rule đã duyệt, giữ raw value. |
| Sai danh mục | Mã quốc gia hoặc đơn vị đo không nằm trong danh mục đích. | Mapping sang mã hợp lệ nếu có căn cứ; nếu không, quarantine. |
| Trùng lặp | Một khách hàng có nhiều mã cho cùng thực thể. | Matching, xác minh và quyết định hợp nhất theo owner. |
| Không hợp lệ về quan hệ | Plant không thuộc company code theo mô hình đích. | Kiểm tra mapping tổ chức và sửa quan hệ tại nguồn/rule. |
| Không nhất quán | Điều khoản thanh toán khác giữa CRM và ERP cũ. | Áp dụng source-of-record hoặc yêu cầu owner quyết định. |
| Lỗi nghiệp vụ | Tồn kho âm trong phạm vi không cho phép hoặc đơn mở không có đối tác hợp lệ. | Phân tích giao dịch và xử lý theo chính sách; không tự loại bỏ. |

Mỗi lỗi cần có mã, dataset, khóa bản ghi, trường, giá trị nguồn, rule vi phạm, severity, owner xử lý, hạn và trạng thái. Bản ghi bị quarantine phải có khả năng truy ngược về raw extract.

## 6. Transform – làm sạch, mapping và chuyển đổi

### 6.1. Lập mapping source-to-target

Mapping specification là tài liệu trung tâm của transform. Mỗi trường nên có:

| Thuộc tính mapping | Nội dung |
|---|---|
| Source field | Hệ thống/bảng/trường nguồn. |
| Target object/field | Đối tượng và trường ERP đích. |
| Business definition | Ý nghĩa nghiệp vụ của giá trị. |
| Transformation rule | Sao chép, tra cứu, ghép/tách, quy đổi, tính toán hoặc mặc định. |
| Reference/crosswalk | Bảng mapping mã nguồn sang mã đích. |
| Null/default behavior | Xử lý null, blank, zero và giá trị thiếu. |
| Validation rule | Kiểm tra trước/sau transform. |
| Owner/approver | Người xác nhận mapping và ngoại lệ. |
| Version/effective date | Phiên bản rule và ngày hiệu lực. |
| Test cases | Dữ liệu mẫu và kết quả mong đợi. |

Không chỉ ghi “map theo bảng chuyển đổi”. Cần lưu bảng crosswalk, nguồn tạo bảng, người duyệt, phiên bản và cách xử lý mã không tìm thấy.

### 6.2. Chuẩn hóa và làm sạch

Các thao tác thường gặp:

- Chuẩn hóa khoảng trắng, chữ hoa/thường, dấu và encoding.
- Chuẩn hóa địa chỉ, mã quốc gia, số điện thoại và định dạng ngày.
- Chuẩn hóa đơn vị đo, tiền tệ, mã trạng thái và danh mục.
- Tách/ghép trường theo định nghĩa đích.
- Phát hiện và xử lý trùng theo quy tắc matching.
- Chuẩn hóa tên, mã và quan hệ tổ chức.
- Loại bản ghi ngoài phạm vi theo điều kiện được duyệt.

Làm sạch không đồng nghĩa với thay đổi tùy ý để dữ liệu “trông đẹp”. Mọi thay đổi có thể ảnh hưởng ý nghĩa, pháp lý, tài chính hoặc định danh cần căn cứ và owner xác nhận. Không tự suy đoán tên pháp nhân, tài khoản ngân hàng, mã thuế hoặc đơn vị tính.

### 6.3. Xử lý duplicate và survivorship

Khi nhiều bản ghi có thể đại diện cùng một thực thể, cần:

1. Xác định tiêu chí matching: mã số thuế, mã định danh, tên, địa chỉ, số điện thoại hoặc tổ hợp trường.
2. Phân biệt bản ghi chắc chắn trùng với bản ghi chỉ giống nhau.
3. Xác định bản ghi chuẩn và quy tắc survivorship theo từng thuộc tính.
4. Lưu cross-reference giữa mã cũ và mã đích.
5. Giữ lịch sử giao dịch và liên kết chứng từ.
6. Ghi nhận người quyết định hợp nhất và lý do.

Không hợp nhất chỉ vì hai tên giống nhau; hai chi nhánh hoặc pháp nhân liên quan có thể là các đối tượng khác nhau. Quy tắc phải được data owner phê duyệt.

### 6.4. Chuyển đổi số, ngày giờ và tiền tệ

Các rủi ro thường bị bỏ sót:

- Số thập phân và dấu phân cách hàng nghìn.
- Độ chính xác, làm tròn và scale của trường tiền/số lượng.
- Đơn vị đo cơ sở và hệ số quy đổi.
- Múi giờ, daylight saving nếu có, ngày giờ UTC/local và thời điểm hiệu lực.
- Tỷ giá, loại tỷ giá, ngày tỷ giá và đồng tiền chức năng/báo cáo.
- Giá trị âm, số 0, null và số lượng lẻ.

Ví dụ, nếu nguồn lưu ngày theo định dạng ngày-tháng-năm còn đích nhận tháng-ngày-năm, một chuỗi có thể được diễn giải sai mà không báo lỗi định dạng. Cần dùng kiểu dữ liệu và quy tắc parse rõ ràng, kiểm tra biên ngày/tháng và đối chiếu số mẫu.

### 6.5. Giá trị mặc định và quy tắc suy diễn

Chỉ dùng default khi:

- Có căn cứ nghiệp vụ và owner phê duyệt.
- Biết rõ trường hợp nào được áp dụng.
- Có thể phân biệt giá trị thật với giá trị mặc định.
- Không làm sai hạch toán, quyền, thuế, trạng thái hoặc nghĩa vụ.
- Có log để truy lại bản ghi đã nhận default.

Không dùng một giá trị chung như “OTHER”, “0000” hoặc ngày hiện tại để lấp mọi trường thiếu nếu điều đó làm dữ liệu có vẻ hợp lệ nhưng sai ý nghĩa.

## 7. Validate – kiểm tra trước khi load

Validation cần được thực hiện trên dữ liệu đã transform trước khi nạp. Có thể chia thành nhiều lớp.

### 7.1. Schema và cấu trúc

- Đúng tên đối tượng, trường, kiểu, độ dài và định dạng.
- Không thiếu trường bắt buộc theo schema đích.
- Giá trị enum/code thuộc danh mục được phép.
- Không có trường thừa hoặc cột bị lệch do delimiter/encoding.
- Tệp được gắn đúng dataset, phiên bản mapping và lần chạy.

### 7.2. Kiểm tra nghiệp vụ và quan hệ

- Khách hàng/nhà cung cấp có trạng thái và phạm vi tổ chức hợp lệ.
- Vật tư có đơn vị tính, plant, nhóm hàng và thuộc tính cần thiết.
- Company code, plant, storage location, cost center và profit center có quan hệ hợp lệ.
- Giao dịch mở tham chiếu đến master data đang hoạt động.
- Trạng thái đơn hàng, số lượng còn lại và số đã xử lý nhất quán.
- Kỳ kế toán, tiền tệ, mã thuế và tài khoản phù hợp rule.

### 7.3. Kiểm tra trùng và toàn vẹn

- Khóa đích duy nhất trong phạm vi yêu cầu.
- Không tạo hai bản ghi cho cùng một thực thể nếu chính sách yêu cầu duy nhất.
- Tất cả khóa ngoại tham chiếu đến bản ghi cha hợp lệ.
- Không có bản ghi con mồ côi.
- Quan hệ một-nhiều/nhiều-nhiều đúng với thiết kế.

### 7.4. Kiểm tra control totals

Control totals là các số kiểm soát để so sánh giữa nguồn, staging, transformed và đích. Tùy dữ liệu, có thể dùng:

- Số bản ghi theo trạng thái, pháp nhân, loại giao dịch.
- Tổng số lượng theo vật tư/đơn vị/kho.
- Tổng giá trị theo tiền tệ, tài khoản, kỳ và pháp nhân.
- Tổng nợ/có, số dư công nợ và tồn kho.
- Min/max ngày, số chứng từ, số lượng null và duplicate.

Không cộng các giá trị khác tiền tệ hoặc khác đơn vị đo nếu chưa quy đổi theo quy tắc được duyệt. Control total cần định nghĩa rõ phạm vi, đơn vị và cách tính.

### 7.5. Quyết định pass, reject và quarantine

Mỗi rule cần định nghĩa mức độ:

- **Hard reject:** không thể nạp vì sai cấu trúc, thiếu khóa hoặc vi phạm kiểm soát trọng yếu.
- **Quarantine:** giữ riêng để owner/steward xác minh; không đưa vào giao dịch cho đến khi có quyết định.
- **Warning:** có thể nạp nếu rule cho phép và người chịu trách nhiệm theo dõi.
- **Pass:** đáp ứng điều kiện đã định nghĩa.

Không dùng một tỷ lệ pass tổng thể để bù cho lỗi critical. Một bản ghi sai tài khoản ngân hàng có thể phải chặn dù 99,9% các bản ghi khác đạt.

## 8. Load – nạp dữ liệu vào ERP đích

### 8.1. Chuẩn bị load plan

Trước khi nạp cần xác định:

- Dataset và phiên bản load-ready được phê duyệt.
- Đối tượng ERP, phương thức tải và quyền kỹ thuật.
- Thứ tự phụ thuộc giữa master data, opening balances và giao dịch mở.
- Batch size, thời gian chạy, giới hạn API/import và khả năng retry.
- Quy tắc insert/update/upsert và xử lý bản ghi đã tồn tại.
- Cách xử lý lỗi một phần, rollback và chạy lại.
- Log, control totals và người theo dõi.
- Cửa sổ nạp, thông báo và điều kiện dừng.

### 8.2. Thứ tự tải theo quan hệ phụ thuộc

Thứ tự thực tế phụ thuộc ERP, nhưng thường cần xem xét:

1. Reference data và cấu hình tổ chức cần thiết.
2. Master data nền như tài khoản, khách hàng, nhà cung cấp, vật tư và đơn vị.
3. Quan hệ mở rộng theo pháp nhân/plant/sales area/purchasing organization.
4. Số dư đầu kỳ và tồn kho theo cấu trúc tài chính/kho đã xác nhận.
5. Giao dịch đang mở như đơn mua, đơn bán, công nợ và lệnh sản xuất.
6. Liên kết chứng từ, tệp đính kèm và dữ liệu lịch sử được chọn.

Nếu nạp giao dịch trước khi master data hoặc quan hệ tổ chức sẵn sàng, hệ thống có thể từ chối hoặc tạo dữ liệu không nhất quán. Load plan phải có dependency graph và xác định các dataset có thể chạy song song.

### 8.3. Phương pháp load

| Phương pháp | Mô tả | Lưu ý |
|---|---|---|
| Import/template | Tải qua công cụ nhập liệu hoặc mẫu do ERP cung cấp. | Phù hợp khối lượng và cấu trúc được công cụ hỗ trợ; cần kiểm tra giới hạn. |
| API/service | Gọi API hoặc dịch vụ tích hợp. | Quản lý authentication, rate limit, version, retry và idempotency. |
| ETL connector/bulk load | Dùng công cụ migration hoặc connector chuyên dụng. | Cần log, checkpoint, mapping version và khả năng restart. |
| Database-level load | Nạp trực tiếp ở lớp database nếu nhà cung cấp cho phép. | Chỉ sử dụng theo phương thức được hỗ trợ; tránh ghi trực tiếp bảng ứng dụng không có cam kết. |

Ưu tiên cơ chế nhập liệu/migration được nhà cung cấp hỗ trợ. Không ghi trực tiếp vào bảng nội bộ của ERP nếu điều đó có thể bỏ qua business logic, kiểm tra, audit hoặc làm mất hỗ trợ chính thức.

### 8.4. Idempotency và chạy lại an toàn

Một job có thể thất bại giữa chừng hoặc bị gửi lại. Cần bảo đảm chạy lại không tạo bản ghi trùng hoặc nhân đôi số dư. Các cách kiểm soát có thể gồm:

- External key/cross-reference ổn định.
- Batch ID và load run ID.
- Upsert có điều kiện hoặc kiểm tra bản ghi đã tồn tại.
- Checkpoint theo lô và trạng thái từng bản ghi.
- Idempotency key cho API.
- Quy tắc xóa/đảo giao dịch chỉ khi được hỗ trợ và phê duyệt.

Không mặc định có thể rollback toàn bộ bằng cách xóa các bản ghi đã tải. Với dữ liệu kế toán hoặc giao dịch đã phát sinh, cần cơ chế đảo/điều chỉnh theo quy tắc ERP và lưu vết.

### 8.5. Theo dõi load và xử lý lỗi

Mỗi lần chạy nên ghi:

- Dataset, source snapshot, transform version và target environment.
- Thời gian bắt đầu/kết thúc, số bản ghi đọc/đã xử lý/đã nạp/từ chối.
- Số lỗi theo mã và severity.
- Batch/record ID, khóa nguồn và khóa đích.
- Control totals trước/sau.
- Người chạy, người giám sát và phê duyệt.
- Trạng thái hoàn tất, retry hoặc dừng.

Nếu job nạp một phần, không chạy lại toàn bộ mà chưa xác định bản ghi nào đã thành công. Trước tiên đối soát trạng thái từng lô, xác định khóa đã tạo và chọn phương thức tiếp tục an toàn.

## 9. Validate sau load và reconciliation

### 9.1. Kiểm tra dữ liệu thực tế trong ERP

Sau load, kiểm tra:

- Bản ghi tồn tại ở đúng đối tượng và đúng phạm vi tổ chức.
- Trường quan trọng giữ đúng giá trị và mapping.
- Quan hệ giữa master, giao dịch và đối tượng tổ chức hợp lệ.
- Trạng thái, ngày hiệu lực, tiền tệ, đơn vị và quyền đúng.
- Người dùng có thể thực hiện kịch bản nghiệp vụ liên quan.
- Báo cáo, truy vấn và giao diện hiển thị đúng.

Không chỉ đọc log thành công của công cụ tải. Cần truy vấn hoặc dùng chức năng ERP để xác nhận dữ liệu đã được ghi nhận và có thể sử dụng theo quy trình.

### 9.2. Các lớp đối soát

| Loại đối soát | Mục tiêu | Ví dụ |
|---|---|---|
| Count reconciliation | Đếm số bản ghi theo phạm vi/trạng thái. | Số khách hàng hoạt động nguồn so với đích sau khi trừ bản ghi loại trừ/hợp nhất đã duyệt. |
| Field reconciliation | So sánh giá trị trường trọng yếu. | Mã số thuế, đơn vị tính, ngày hiệu lực, tài khoản và tiền tệ. |
| Relationship reconciliation | Kiểm tra quan hệ giữa đối tượng. | Supplier–company code, material–plant, customer–sales area. |
| Quantity reconciliation | So sánh số lượng theo đơn vị và địa điểm. | Tồn kho theo plant, kho, batch và đơn vị tính cơ sở. |
| Financial reconciliation | So sánh số dư và tổng giá trị. | Công nợ, sổ cái, tồn kho định giá, tổng nợ/có. |
| Transaction reconciliation | Kiểm tra trạng thái và số lượng còn mở. | Đơn mua, đơn bán, hóa đơn và giao dịch chưa hoàn tất. |
| Business validation | Xác nhận người dùng thực hiện được quy trình. | Tạo đơn, nhận hàng, ghi hóa đơn, thanh toán thử theo kịch bản. |

### 9.3. Đối soát số lượng và giá trị

Ví dụ, số dư đầu kỳ được chuyển theo bốn nhóm tài khoản minh họa:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền mặt/tiền gửi | 120.000.000 | 0 |
| Hàng tồn kho | 75.000.000 | 0 |
| Phải trả nhà cung cấp | 0 | 45.000.000 |
| Vốn chủ sở hữu/số dư đối ứng | 0 | 150.000.000 |
| **Tổng** | **195.000.000** | **195.000.000** |

Trong ví dụ, tổng nợ và tổng có đều là 195.000.000 VND. Điều đó mới chứng minh cân bằng số học ở phạm vi minh họa; vẫn phải đối chiếu từng tài khoản, pháp nhân, kỳ, đối tượng công nợ, tiền tệ và nguồn sổ. Một tổng nợ/có cân bằng không chứng minh mapping tài khoản hoặc số dư từng đối tượng là đúng.

### 9.4. Phân tích chênh lệch

Khi nguồn và đích không khớp, phân loại:

- Chênh lệch do phạm vi hoặc điều kiện lọc.
- Bản ghi bị loại trừ/hợp nhất theo quyết định.
- Sai mapping hoặc transform.
- Dữ liệu nguồn không đầy đủ/không chính xác.
- Lỗi tải, tải trùng hoặc tải thiếu.
- Khác biệt thời điểm snapshot/delta.
- Quy tắc làm tròn, tiền tệ hoặc đơn vị đo.
- Lỗi quan hệ hoặc logic nghiệp vụ.

Mỗi chênh lệch cần có giá trị nguồn/đích, nguyên nhân, mức độ, owner, hành động, hạn và bằng chứng đóng. Không tự tạo bút toán điều chỉnh hoặc thay đổi mapping chỉ để làm tổng khớp mà chưa có phê duyệt chuyên môn.

## 10. Mock migration, rehearsal và cải tiến qua từng vòng

### 10.1. Vì sao cần nhiều vòng chạy thử?

Một vòng mock migration giúp kiểm tra toàn bộ quy trình trước khi cutover. Thường có:

- **Mock 1:** xác minh khả năng trích xuất, mapping, công cụ, khối lượng và lỗi dữ liệu lớn.
- **Mock 2:** xác nhận rule đã sửa, đối soát, thời gian chạy và quy trình xử lý lỗi.
- **Final rehearsal:** chạy gần giống cutover thật, dùng snapshot/cut-off đại diện, đo thời gian, kiểm tra delta, người trực, rollback và sign-off.

Số vòng tùy độ phức tạp, chất lượng nguồn và rủi ro. Không phải cứ đủ ba vòng là sẵn sàng; mỗi vòng phải có mục tiêu, tiêu chí exit và hành động cải thiện.

### 10.2. Đo thời gian và năng lực

Ghi lại thời lượng cho từng bước: extract, transfer, profiling, transform, validate, load, post-load validation và reconciliation. Đo theo dataset, batch và pháp nhân để nhận diện nút thắt.

Nếu lần chạy thử mất 18 giờ nhưng cửa sổ cutover chỉ có 10 giờ, cần tối ưu truy vấn, chia lô, chạy song song có kiểm soát, tăng tài nguyên hoặc giảm phạm vi lịch sử. Không bỏ validation hoặc reconciliation để rút ngắn thời gian.

### 10.3. Tiêu chí exit của mock

- Phạm vi và snapshot được kiểm soát.
- Mapping và transform version được duyệt.
- Tỷ lệ lỗi nằm trong ngưỡng đã định, không còn lỗi critical chưa xử lý.
- Count/value/relationship reconciliation đạt hoặc có ngoại lệ được chấp thuận.
- Load có thể chạy lại an toàn và không tạo trùng.
- Thời gian chạy đáp ứng cửa sổ dự kiến có buffer.
- Có đủ người, quyền, môi trường và hỗ trợ.
- Runbook, log, rollback/recovery và bằng chứng được hoàn thiện.

## 11. Cutover – chuyển dữ liệu chính thức

### 11.1. Lập kế hoạch cutover

Cutover plan phải quy định:

- Ngày giờ và múi giờ, cửa sổ dừng hệ thống cũ.
- Thời điểm khóa giao dịch và quy trình xử lý giao dịch khẩn cấp.
- Snapshot cuối, delta extraction và checkpoint.
- Người chịu trách nhiệm cho từng dataset và bước.
- Thứ tự load, thời lượng, dependency và điểm kiểm tra.
- Control totals, reconciliation và người ký.
- Điều kiện Go/No-Go, rollback/recovery và business fallback.
- Kênh liên lạc, escalation, người ra quyết định và lịch cập nhật.

### 11.2. Xử lý delta và giao dịch phát sinh

Sau mock cuối, dữ liệu nguồn có thể tiếp tục thay đổi. Kế hoạch cần xác định:

1. Mốc full snapshot hoặc baseline.
2. Cách ghi nhận thay đổi kể từ baseline.
3. Thời điểm ngừng ghi dữ liệu hoặc khóa giao dịch.
4. Cách trích xuất delta cuối và xử lý bản ghi bị cập nhật nhiều lần.
5. Thứ tự nạp delta và xử lý phụ thuộc.
6. Đối soát tổng cuối trước khi mở ERP mới.

Nếu hệ thống cũ và ERP mới cùng nhận giao dịch trong một giai đoạn, cần quy định rõ hệ thống nào là nguồn ghi chính cho từng loại giao dịch, cách đồng bộ và cách ngăn xử lý trùng.

### 11.3. Go/No-Go và rollback

Không mở ERP cho người dùng chỉ vì load job đã hoàn tất. Go-live cần đạt các điều kiện như:

- Dữ liệu critical đã được load và validate.
- Số dư, công nợ, tồn kho và giao dịch mở đã đối soát theo tiêu chí.
- Không còn lỗi critical chưa được xử lý hoặc chấp thuận hợp lệ.
- Tài khoản, quyền, tích hợp và quy trình vận hành sẵn sàng.
- Owner từng miền và Finance ký xác nhận phạm vi.
- Program sponsor/steering committee ra quyết định theo thẩm quyền.

Rollback cần xác định điều kiện kích hoạt và cách xử lý dữ liệu phát sinh sau thời điểm mở hệ thống. Có thể không thể quay lại đơn giản nếu đã phát sinh hóa đơn, thanh toán hoặc giao dịch pháp lý. Vì vậy phải có phương án recovery và business fallback đã diễn tập, không chỉ một nút restore database.

## 12. Bảo mật, kiểm toán và quản lý ngoại lệ

Migration thường tập trung dữ liệu lớn, bao gồm thông tin khách hàng, nhân viên, nhà cung cấp và dữ liệu tài chính. Cần:

- Cấp quyền theo nhiệm vụ, phạm vi và thời hạn; hạn chế tài khoản đặc quyền.
- Mã hóa khi truyền và lưu theo chính sách.
- Giới hạn vị trí staging, người truy cập, tải xuống và chia sẻ.
- Mask hoặc giả lập dữ liệu nhạy cảm trong môi trường non-prod khi cần.
- Lưu log extraction, transform, load, truy cập, phê duyệt và thay đổi rule.
- Giữ raw extract theo thời hạn và chính sách lưu trữ được duyệt.
- Quản lý tệp tạm, bản sao và xóa an toàn sau khi hoàn tất.
- Ghi nhận ngoại lệ, lý do, owner, người duyệt và hạn xử lý.

Không để dữ liệu migration được gửi qua email cá nhân hoặc thư mục chia sẻ không kiểm soát. Đối tác chỉ được truy cập tập dữ liệu tối thiểu cần thiết và phải tuân thủ thỏa thuận xử lý dữ liệu.

## 13. Vai trò và trách nhiệm trong quy trình ETL

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Phê duyệt phạm vi, định nghĩa, mapping nghiệp vụ, rule chất lượng, ngoại lệ và sign-off miền. |
| **Data steward** | Profiling, quản lý issue, xác minh rule, theo dõi chất lượng và chuẩn bị bằng chứng. |
| **Source system owner** | Cấp quyền trích xuất, xác nhận dữ liệu nguồn, snapshot và giải thích cấu trúc. |
| **Migration lead** | Điều phối kế hoạch, dependency, runbook, mock cycles, cutover và báo cáo. |
| **ETL/developer team** | Xây dựng extract/transform/load, log, retry, kiểm soát phiên bản và xử lý kỹ thuật. |
| **Functional lead/key user** | Xác nhận mapping, kịch bản nghiệp vụ và kết quả dữ liệu sau load. |
| **Finance/controller** | Xác nhận số dư, công nợ, tồn kho định giá, tài khoản và đối soát tài chính. |
| **Integration lead** | Quản lý nguồn/đích tích hợp, delta, endpoint, retry và đối soát hai đầu. |
| **Security/IT operations** | Bảo mật, quyền, môi trường, monitoring, backup và hỗ trợ. |
| **PMO/program sponsor** | Quản lý mốc, nguồn lực, rủi ro, Go/No-Go và chấp nhận ngoại lệ theo thẩm quyền. |
| **Đối tác ERP** | Cung cấp công cụ, mapping kỹ thuật, tải thử, log, hướng dẫn và bàn giao theo SOW. |

Đối tác có thể xác nhận job đã chạy đúng kỹ thuật; data owner và các validator nghiệp vụ vẫn phải xác nhận ý nghĩa, chất lượng và phạm vi dữ liệu. Không gộp tất cả chữ ký thành một xác nhận “migration complete”.

## 14. Ví dụ xuyên suốt: ETL cho master data nhà cung cấp

### 14.1. Phạm vi giả định

Một doanh nghiệp cần chuyển hồ sơ nhà cung cấp từ hệ thống cũ sang ERP mới. Snapshot nguồn có **12.000 bản ghi thuộc phạm vi sơ bộ**. Profiling phát hiện **30 bản ghi trong 15 cặp trùng lặp được xác minh**; theo quy tắc hợp nhất đã duyệt, mỗi cặp giữ một hồ sơ chuẩn nên giảm 15 bản ghi dư. Có **5 hồ sơ** thiếu thông tin pháp lý bắt buộc theo chính sách áp dụng và được đưa vào quarantine để xác minh.

Phạm vi và kết quả dự kiến:

| Thành phần | Số lượng | Cách xử lý |
|---|---:|---|
| Bản ghi nguồn thuộc phạm vi sơ bộ | 12.000 | Extract và lưu raw snapshot. |
| Bản ghi dư do 15 cặp trùng | 15 | Hợp nhất theo quyết định, giữ cross-reference. |
| Hồ sơ chuẩn sau xử lý duplicate | 11.985 | Đưa qua validation tiếp theo. |
| Hồ sơ quarantine do thiếu trường bắt buộc | 5 | Không nạp để giao dịch cho đến khi được xác minh. |
| Hồ sơ đủ điều kiện load | 11.980 | Transform và nạp vào ERP. |

Phép tính: 12.000 − 15 − 5 = **11.980 hồ sơ đủ điều kiện load**. Con số chỉ là dữ kiện minh họa; trong thực tế cần chứng minh từng nhóm bằng danh sách bản ghi và quyết định của owner.

### 14.2. Extract

Source owner trích xuất các trường mã nguồn, tên pháp lý, mã số thuế, địa chỉ, trạng thái, điều khoản mua, company code và thông tin liên quan theo phạm vi đã duyệt. Tệp raw được lưu chỉ đọc, gắn thời điểm snapshot, schema version, số dòng và checksum.

### 14.3. Transform

- Chuẩn hóa tên/địa chỉ theo rule được duyệt.
- Mapping mã nhà cung cấp nguồn sang mã đích.
- Kiểm tra mã số thuế và phân loại pháp lý theo phạm vi.
- Hợp nhất 15 bản ghi dư thành 15 hồ sơ chuẩn tương ứng, lưu cross-reference.
- Giữ 5 hồ sơ thiếu trường bắt buộc trong quarantine; không tự tạo giá trị mặc định.
- Mapping quan hệ supplier–company code và điều khoản mua.

### 14.4. Validate và load

Trước load, kiểm tra khóa duy nhất, trường bắt buộc, trạng thái, quan hệ pháp nhân, định dạng và danh sách quarantine. Sau khi owner xác nhận 11.980 hồ sơ đủ điều kiện, migration team nạp theo batch có run ID, external key và log từng bản ghi.

Sau load, đối chiếu số bản ghi đích, thuộc tính trọng yếu, quan hệ company code và trạng thái được phép giao dịch. Xác minh 5 hồ sơ quarantine không thể được dùng để tạo đơn mua hoặc thanh toán theo quyền và trạng thái thiết kế.

### 14.5. Sign-off

Procurement data owner xác nhận phạm vi và hồ sơ nhà cung cấp; Tax/Compliance xác nhận trường chuyên môn; Treasury/AP xác nhận thuộc tính thanh toán; steward tổng hợp chất lượng và ngoại lệ; migration lead xác nhận log tải và đối soát kỹ thuật. Chỉ đóng miền khi bằng chứng khớp và ngoại lệ được xử lý hoặc chấp thuận theo thẩm quyền.

## 15. KPI và các sai lầm thường gặp

### 15.1. KPI migration

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ extract đầy đủ | Bản ghi được trích xuất hợp lệ / bản ghi dự kiến trong scope. | Đánh giá extraction và bộ lọc. |
| Tỷ lệ transform đạt | Bản ghi qua transform/validation / bản ghi đủ điều kiện transform. | Đánh giá mapping và chất lượng nguồn. |
| Tỷ lệ load thành công | Bản ghi nạp thành công / bản ghi được phê duyệt load. | Đánh giá độ ổn định kỹ thuật của load. |
| Tỷ lệ reconciliation đạt | Dataset/control total đạt tiêu chí / tổng dataset/control total cần đối soát. | Đánh giá tính đúng đắn sau load. |
| Tỷ lệ lỗi critical còn mở | Số lỗi critical chưa đóng hoặc chưa được xử lý hợp lệ. | Theo dõi điều kiện chặn cutover. |
| Thời gian chạy end-to-end | Thời gian từ extract đến hoàn tất validation/reconciliation. | Kiểm tra khả năng đáp ứng cửa sổ cutover. |
| Tỷ lệ chạy lại không phát sinh trùng | Batch retry an toàn / tổng batch cần retry. | Đánh giá idempotency và recovery. |
| Tỷ lệ ngoại lệ quá hạn | Ngoại lệ quá SLA / tổng ngoại lệ đang mở. | Đánh giá quản trị issue và trách nhiệm owner. |

Phải tách KPI kỹ thuật và KPI nghiệp vụ. Load success 100% không có nghĩa reconciliation 100% hoặc data quality đạt. Mỗi KPI cần định nghĩa mẫu số, phạm vi, nguồn và cửa sổ đo.

### 15.2. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Trích xuất không có scope hoặc snapshot rõ. | Không tái lập được dữ liệu và phát sinh thiếu/thừa. | Có extraction specification, filter, timestamp và control totals. |
| Sửa raw extract trực tiếp. | Mất bằng chứng nguồn và khó điều tra. | Giữ raw read-only, transform trên bản sao có version. |
| Mapping chỉ dựa trên tên trường. | Sai ý nghĩa, đơn vị, trạng thái hoặc tài khoản. | Có business definition và owner duyệt mapping. |
| Dùng default để lấp mọi dữ liệu thiếu. | Dữ liệu giả hợp lệ, sai nghiệp vụ. | Chỉ dùng default có căn cứ; trường trọng yếu phải quarantine. |
| Chỉ kiểm tra count. | Bản ghi có thể đủ nhưng giá trị/quan hệ sai. | Đối soát field, relationship, quantity, financial và business. |
| Nạp lại toàn bộ khi job lỗi một phần. | Tạo trùng hoặc nhân đôi số dư/giao dịch. | Có batch ID, external key, checkpoint và idempotency. |
| Nạp giao dịch trước master data. | Quan hệ tham chiếu lỗi hoặc chứng từ không hợp lệ. | Quản lý dependency graph và thứ tự load. |
| Không xử lý delta/cut-off. | Mất hoặc nhân đôi giao dịch quanh thời điểm chuyển đổi. | Có snapshot, watermark, delta và quy tắc khóa giao dịch. |
| Đối tác tự ký sign-off nghiệp vụ. | Doanh nghiệp không sở hữu quyết định chất lượng dữ liệu. | Phân biệt xác nhận kỹ thuật và xác nhận nghiệp vụ. |
| Rút ngắn cutover bằng cách bỏ validation. | Sai lệch đi vào PROD và khó khắc phục. | Tối ưu công cụ/lịch, giữ các hard gate và rehearsal. |

## 16. Checklist và bài tập áp dụng

### 16.1. Checklist quy trình ETL/ELT

- [ ] Phạm vi dữ liệu, ngày chốt, pháp nhân, trạng thái và quy tắc loại trừ đã được duyệt.
- [ ] Source of record và source owner được xác định theo miền/thuộc tính.
- [ ] Extraction specification có filter, schema, mode, snapshot và control totals.
- [ ] Raw extract được lưu bất biến, có version, quyền và log.
- [ ] Profiling đã kiểm tra completeness, validity, uniqueness, consistency và quan hệ.
- [ ] Mapping source-to-target, crosswalk và transform rule có owner phê duyệt.
- [ ] Duplicate, null, default, đơn vị, tiền tệ, ngày giờ và ngoại lệ có quy tắc.
- [ ] Pre-load validation đạt; lỗi critical được chặn hoặc quarantine.
- [ ] Load plan có dependency, batch, retry, idempotency và rollback/recovery.
- [ ] Post-load validation kiểm tra dữ liệu thực tế trong ERP.
- [ ] Reconciliation gồm count, field, relationship, quantity, value và business test.
- [ ] Mock migration và final rehearsal đạt tiêu chí exit, thời lượng và nguồn lực.
- [ ] Delta, cut-off, freeze và giao dịch phát sinh được xử lý rõ.
- [ ] Data owner/Finance/Process owner ký theo miền và bằng chứng cụ thể.
- [ ] Cutover có Go/No-Go, phương án recovery, người quyết định và hỗ trợ vận hành.

### 16.2. Bài tập

Một doanh nghiệp triển khai ERP mới cho hai pháp nhân. Nhóm migration cần chuyển:

- Master data vật tư.
- Số dư tồn kho tại thời điểm chốt.
- Đơn mua còn mở.

Trong mock migration, nhóm phát hiện:

1. Một số vật tư dùng đơn vị mua là thùng nhưng đơn vị tồn kho là chiếc; hệ số quy đổi giữa hai hệ thống không giống nhau.
2. Một số dòng tồn kho có số lượng đúng nhưng plant/storage location mapping sai.
3. Một phần đơn mua đã nhận hàng một phần trong hệ thống cũ nhưng dữ liệu nhận hàng được trích xuất muộn hơn snapshot đơn mua.
4. Load job bị timeout sau khi đã nạp một phần batch; nhóm đề xuất chạy lại toàn bộ tệp.

Hãy trả lời:

1. Những vấn đề nào phải xử lý ở profiling/mapping/transform, vấn đề nào thuộc extraction strategy?
2. Ai cần xác nhận đơn vị tính và hệ số quy đổi? Cần kiểm tra những tổng nào?
3. Làm thế nào phát hiện và xử lý sai plant/storage location trước khi mở giao dịch?
4. Snapshot đơn mua và dữ liệu nhận hàng cần đồng bộ ra sao để tính đúng số lượng còn mở?
5. Vì sao không nên chạy lại toàn bộ tệp ngay sau timeout? Cần thông tin nào để retry an toàn?
6. Nêu các điều kiện reconciliation và sign-off trước cutover.

### 16.3. Gợi ý tự đối chiếu

1. Đơn vị tính/hệ số quy đổi và mapping plant/kho thuộc profiling, mapping, transform và validation; việc dữ liệu nhận hàng đến muộn là vấn đề extraction snapshot/delta và tính nhất quán thời điểm.
2. Product/material owner hoặc Engineering xác nhận quy cách; Supply Chain/Warehouse xác nhận vận hành; Finance/Cost Accounting đánh giá ảnh hưởng định giá. Cần kiểm tra số lượng theo đơn vị cơ sở, theo vật tư/plant/kho, giá trị tồn kho và chênh lệch quy đổi.
3. Dùng mapping đã duyệt và relationship validation giữa company code–plant–storage location; quarantine dòng sai; đối chiếu số lượng và giá trị theo đúng địa điểm trước khi cho phép sử dụng.
4. Xác định snapshot/sequence nhất quán, watermark và cut-off; trích delta nhận hàng đến cùng mốc; tính lại số lượng đặt, đã nhận, đã hủy và còn mở. Không ghép hai snapshot không cùng thời điểm mà không có quy tắc bù.
5. Batch có thể đã nạp một phần; chạy lại toàn bộ có thể tạo bản ghi trùng hoặc nhân đôi số dư. Cần batch ID, run ID, external key, trạng thái từng bản ghi, log lỗi, checkpoint và cơ chế idempotent/upsert được hỗ trợ.
6. Reconciliation phải xác nhận count, quantity, value, quan hệ vật tư–plant–kho, trạng thái đơn mua còn mở, số nhận hàng, lỗi critical và các ngoại lệ được owner chấp thuận. Material owner, Warehouse/Operations, Procurement và Finance ký theo phạm vi trách nhiệm.

**Điểm cần ghi nhớ:** Quy trình extract, transform, validate và load là chuỗi kiểm soát dữ liệu từ nguồn đến ERP đích. Extract phải có phạm vi và snapshot nhất quán; transform phải có mapping, quy tắc và owner; validation phải kiểm tra cả cấu trúc, nghiệp vụ và quan hệ; load phải có thứ tự, log và khả năng chạy lại an toàn; reconciliation phải chứng minh số lượng và giá trị đúng. Chỉ khi các miền dữ liệu có bằng chứng và người có thẩm quyền xác nhận, chương trình mới có cơ sở đưa dữ liệu vào cutover và vận hành.
