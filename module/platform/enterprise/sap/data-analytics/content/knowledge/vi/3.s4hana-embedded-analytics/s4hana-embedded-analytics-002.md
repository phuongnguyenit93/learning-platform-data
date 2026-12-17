# Tìm báo cáo chuẩn phù hợp câu hỏi nghiệp vụ

> Tìm báo cáo chuẩn không phải tìm một màn hình có tên gần giống yêu cầu. Phải chứng minh rằng số liệu, phạm vi thời gian, cấp chi tiết và quyền của báo cáo trả lời đúng câu hỏi cần quyết định; một báo cáo mở được hoặc có tổng tiền trùng nhau chưa đủ làm bằng chứng phù hợp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển một câu hỏi nghiệp vụ thành bộ tiêu chí tìm báo cáo gồm chỉ tiêu, đối tượng, thời gian, trạng thái, tiền tệ và phạm vi quyền.
- Phân biệt việc tìm ứng dụng phân tích được SAP cung cấp với việc tìm analytical query hoặc CDS view làm nguồn dữ liệu.
- Lập danh sách ngắn các báo cáo chuẩn và loại ứng viên sai ngữ nghĩa trước khi so sánh giao diện.
- Kiểm chứng một ứng viên bằng chứng từ mẫu, số kiểm soát và tài khoản người dùng đại diện.
- Ghi quyết định dùng chuẩn, cấu hình biến thể hoặc chuyển sang phân tích khoảng trống mà không cam kết tính năng chưa được xác minh.

## 1. Bắt đầu bằng câu hỏi cần trả lời

Một người dùng nói “cần báo cáo doanh thu tháng này” có thể đang muốn biết:

- Giá trị hóa đơn bán hàng được phát hành trong tháng.
- Doanh thu đã hạch toán vào một nhóm tài khoản trên một ledger.
- Tiền khách hàng đã thanh toán trong tháng.
- Doanh thu đã ghi nhận so với kế hoạch kinh doanh.
- Danh sách giao dịch chưa chuyển được sang kế toán để xử lý.

Các đầu ra này có thể chứa những con số giống nhau trong một mẫu nhỏ, nhưng không cùng đối tượng đo. Báo cáo thu tiền không tự trở thành báo cáo doanh thu; danh sách hóa đơn không tự chứng minh số trên sổ cái.

### 1.1. Viết lại câu hỏi thành một hợp đồng ngắn

Mẫu hữu ích là:

**Ai cần ra quyết định gì, dựa trên chỉ tiêu nào, trên tập đối tượng nào, tại thời điểm hoặc trong khoảng thời gian nào, và phải truy được về đâu?**

Ví dụ:

“Kiểm soát viên cần giải thích phát sinh doanh thu đã hạch toán trong kỳ tài chính 11/2026 cho hai company code được giao, theo ledger đã chọn, bằng VND. Người dùng phải xem được đóng góp của từng công ty và đi đến các dòng chứng từ thuộc quyền để giải thích chênh lệch.”

Yêu cầu này khác “doanh thu lũy kế đến cuối tháng 11” và khác “hóa đơn tạo trong tháng 11”. Đối tượng chính là phát sinh kế toán trong kỳ, không phải mọi dữ liệu có từ khóa Sales.

### 1.2. Phiếu câu hỏi trước khi tìm kiếm

| Trường | Nội dung phải chốt | Vì sao ảnh hưởng việc chọn báo cáo |
|---|---|---|
| Quyết định | Theo dõi, giải thích, đối soát hay xử lý chứng từ? | Một overview giúp phát hiện vấn đề có thể không đủ để xử lý từng dòng |
| Đối tượng | Hóa đơn, dòng hàng, dòng kế toán, số dư hay open item? | Đổi đối tượng đo có thể đổi cả công thức và cấp chi tiết |
| Chỉ tiêu | Tên nghiệp vụ, công thức, quy tắc dấu | Hai cột “Amount” chưa chắc cùng nghĩa |
| Thời gian | Posting date, billing date, key date, kỳ hay ngày đến hạn? | Báo cáo hiện tại có thể không trả lời được trạng thái quá khứ |
| Trạng thái | Đã ghi sổ, chưa chuyển, open, cleared, đảo hoặc bị hủy | Bộ lọc mặc định có thể loại mất giao dịch cần đối chiếu |
| Tiền tệ | Company code currency, transaction currency hay display currency | Không cộng tiền khác đồng chỉ vì cùng nằm trong một cột |
| Phạm vi | Hệ nguồn, công ty, ledger, tài khoản, tổ chức | Cùng số chứng từ có thể nằm trong nhiều ngữ cảnh |
| Chiều phân tích | Công ty, khách hàng, profit center, kỳ, loại chứng từ | Báo cáo tổng hợp không nhất thiết hỗ trợ mọi phép phân rã |
| Truy nguồn | Cần thấy khóa nào và mở đối tượng nào? | Có tổng nhưng không có đường giải thích vẫn có thể thiếu đầu ra |
| Quyền | Ai được xem tổng, chi tiết, export và điều hướng? | Tài khoản quản trị không thay được kiểm thử người dùng thật |

Một trường chưa rõ phải được đánh dấu chưa xác nhận. Không tự điền “real time”, “mọi công ty” hoặc “tất cả ledger” để tiện tìm báo cáo.

## 2. Tìm đúng lớp nội dung SAP

### 2.1. Danh mục ứng dụng và đối tượng dữ liệu là hai điểm xuất phát khác nhau

SAP Fiori Apps Reference Library giúp khám phá ứng dụng và xem thông tin liên quan đến sản phẩm, phiên bản và triển khai. Đây là nguồn lập danh sách ứng viên, không phải bằng chứng ứng dụng đã được bật trong hệ thống của doanh nghiệp.

Theo tài liệu SAP về embedded analytics, việc khám phá ứng dụng được cung cấp sẵn khác việc khám phá virtual data model. Các công cụ như Query Browser và View Browser phục vụ việc tìm hiểu query hoặc CDS view. Cần đọc tài liệu đúng edition và release để biết công cụ nào sẵn có và thao tác cụ thể của nó.

| Đang cần tìm | Điểm xuất phát phù hợp | Không được suy ra chỉ từ kết quả tìm |
|---|---|---|
| Một ứng dụng chuẩn cho nghiệp vụ | Fiori Apps Reference Library và tài liệu nghiệp vụ tương ứng | Có trong thư viện nghĩa là tenant đã triển khai và người dùng đã được cấp quyền |
| Một analytical query có thể dùng để phân tích | Query Browser hoặc công cụ tương ứng của release đang dùng | Tìm thấy query nghĩa là đã có một app hoàn chỉnh đáp ứng mọi thao tác |
| Ý nghĩa, trường hoặc quan hệ của CDS view | View Browser và tài liệu CDS đúng sản phẩm | Có CDS view nghĩa là được phép dùng cho mọi loại mở rộng hoặc trích xuất |
| Báo cáo hiện có trong hệ thống | Nội dung được cấp cho người dùng và tài liệu triển khai nội bộ | Không có tile trên trang hiện tại nghĩa là SAP không có ứng viên chuẩn |
| Phần tính toán còn thiếu sau kiểm chứng | Hồ sơ fit-gap trên nguồn và khả năng được hỗ trợ | Phải xây mới ngay trước khi thử bộ lọc hoặc báo cáo chuẩn khác |

Không lấy tên kỹ thuật của CDS view làm tên báo cáo bàn giao cho người dùng. Ngược lại, cũng không coi việc một tile có chữ “Analytics” là bằng chứng đã biết công thức phía sau.

### 2.2. Tìm theo đối tượng và hành động, không chỉ theo tên chỉ tiêu

Lập một bộ từ khóa nhỏ từ phiếu câu hỏi. Ví dụ với phát sinh kế toán:

- Đối tượng: `general ledger`, `journal entry`, `line item`.
- Góc nhìn: `account balance`, `period`, `company code`.
- Hành động: `display`, `analyze`, `compare`.

Với công nợ cần gọi khách hàng:

- Đối tượng: `receivables`, `customer`, `open items`.
- Điều kiện: `overdue`, `key date`, `due date`.
- Hành động: `monitor`, `manage`, `display`.

Từ khóa tiếng Anh giúp đối chiếu tên và tài liệu SAP khi nhãn tiếng Việt của dự án khác bản dịch sản phẩm. Không biến từ khóa tìm kiếm thành định nghĩa nghiệp vụ: `open` trong công nợ và `open period` trong kế toán là hai khái niệm khác nhau.

### 2.3. Thu hẹp phạm vi trước khi so sánh

1. Ghi đúng dòng sản phẩm, edition và phiên bản đã được xác nhận cho hệ thống đích.
2. Tìm một nhóm nhỏ theo nghiệp vụ và từ khóa.
3. Đọc mô tả mục đích, dữ liệu và tính năng chính của từng ứng viên.
4. Đối chiếu thông tin triển khai theo phiên bản đang chọn; tên tab và bố cục của thư viện có thể thay đổi.
5. Ghi nhận app ID hoặc định danh query, tên tài liệu, phiên bản tài liệu và ngày tra cứu.
6. Kiểm tra tình trạng ứng dụng hoặc ứng viên kế nhiệm nếu nâng cấp làm thay đổi khả năng sử dụng.

Không chép yêu cầu kỹ thuật từ một bản hướng dẫn cũ sang release mới chỉ vì app ID giống nhau. Bài này không yêu cầu kích hoạt dịch vụ, sửa role hoặc cấu hình hệ thống; các bước đó cần nhiệm vụ và quyền riêng.

## 3. Lập danh sách ngắn và kiểm tra độ phù hợp

### 3.1. Mỗi ứng viên phải có một dòng hồ sơ

| Cột | Ví dụ nội dung cần ghi |
|---|---|
| Định danh | App ID hoặc query ID thực tế đã tìm thấy, kèm tên |
| Nguồn xác nhận | Link tài liệu đúng sản phẩm và phiên bản |
| Câu hỏi nó trả lời | “Phát sinh từng dòng tài khoản trong kỳ” thay vì “báo cáo tài chính” |
| Mức dữ liệu | Số dư theo tài khoản, dòng kế toán, hóa đơn hoặc tổng theo khách hàng |
| Trường chọn quan trọng | Ledger, company code, posting date/kỳ, currency, trạng thái |
| Công thức/đơn vị cần kiểm | Signed amount, số dư đầu/cuối, loại tiền và quy tắc hiển thị |
| Truy nguồn | Có khóa và đường điều hướng phù hợp, cần kiểm tra quyền nào |
| Bằng chứng hiện có | Chỉ đọc tài liệu, đã chạy mẫu hay đã nghiệm thu theo vai trò |
| Khoảng trống | Thiếu trường, sai thời gian, chưa có quyền hoặc chưa xác minh |
| Quyết định tạm | Giữ để thử, loại theo tiêu chí cụ thể hoặc chờ bằng chứng |

Một ứng viên chưa được chạy vẫn hữu ích, nhưng phải ở trạng thái “chưa kiểm chứng trên hệ thống”, không được ghi “đạt”.

### 3.2. Loại theo điều kiện cứng trước

Những sai khác sau thường chặn việc chấp nhận ứng viên cho yêu cầu hiện tại:

- Đo sai nghiệp vụ, chẳng hạn thu tiền thay cho doanh thu đã hạch toán.
- Chỉ có trạng thái hiện tại trong khi yêu cầu phải tái hiện một ngày chốt đã qua.
- Không thể xác định đúng loại tiền, ledger hoặc phạm vi tổ chức cần đối soát.
- Thiếu cấp chi tiết bắt buộc để giải thích số liệu.
- Chỉ xem được bằng tài khoản quyền rộng, không đáp ứng mô hình quyền đã duyệt.
- Chỉ phù hợp một sản phẩm hoặc phiên bản khác với môi trường đích.

Giao diện đẹp, tốc độ tốt hay nhiều biểu đồ không bù được một điều kiện cứng sai. Chỉ chấm điểm mức tiện dụng giữa các ứng viên đã qua các điều kiện thiết yếu.

### 3.3. Phân biệt thiếu tính năng với thiếu cấu hình hay thiếu bằng chứng

| Phân loại | Dấu hiệu | Cách xử lý trong hồ sơ |
|---|---|---|
| Chuẩn đáp ứng | Có lựa chọn và trường cần thiết, số liệu/quyền đã qua kiểm thử | Ghi cấu hình chạy và bằng chứng; giữ phạm vi đã được chứng minh |
| Cần biến thể/lưu lựa chọn | Cùng nghĩa dữ liệu, chỉ khác bộ lọc hoặc cách bố trí được hỗ trợ | Thử biến thể đúng tính năng của ứng dụng, không gọi đây là sửa công thức nguồn |
| Chưa xác minh | Tài liệu có mô tả nhưng chưa thử trong release hoặc role thực tế | Ghi câu hỏi còn mở và phép thử cần làm |
| Lỗi quyền/cấu hình | Ứng viên phù hợp nhưng người dùng không mở hoặc không thấy phạm vi đúng | Chuyển cho chủ sở hữu cấu hình/quyền, không tạo báo cáo mới để lách kiểm soát |
| Khoảng trống thật | Đầu ra bắt buộc không có ở các ứng viên đã kiểm chứng | Ghi rõ phần thiếu và ranh giới; đề xuất đánh giá mở rộng được hỗ trợ hoặc phương án khác |

Một file Excel cộng thêm công thức thủ công có thể giúp phân tích thử, nhưng không làm báo cáo chuẩn tự có thêm ngữ nghĩa hoặc kiểm soát mà nó chưa đáp ứng. Nếu phải dùng file như một bước vận hành chính thức, bước đó cần được ghi nhận như một phần của sản phẩm bàn giao.

## 4. Quy trình kiểm chứng một báo cáo chuẩn

```mermaid
flowchart TD
    Q["Chốt câu hỏi và đối tượng đo"] --> S["Tìm ứng viên đúng sản phẩm và release"]
    S --> M["Đối chiếu chỉ tiêu, thời gian, grain và tiền tệ"]
    M --> G{"Qua điều kiện cứng?"}
    G -->|Không| X["Ghi lý do loại hoặc khoảng trống"]
    G -->|Có| D["Lập chứng từ mẫu và số kiểm soát độc lập"]
    D --> R["Chạy cùng bộ lọc bằng vai trò đại diện"]
    R --> C["Đối chiếu tổng, phân bổ và khóa chi tiết"]
    C --> A["Thử điều hướng, quyền âm tính và ngoại lệ"]
    A --> F{"Đủ bằng chứng?"}
    F -->|Chưa| O["Ghi câu hỏi mở và phép thử tiếp"]
    F -->|Đủ| H["Chốt báo cáo, biến thể và hồ sơ bàn giao"]
```

### 4.1. Lưu điều kiện chạy như một phần của kết quả

Ít nhất phải có:

- Hệ thống và client hoặc tenant phù hợp cách triển khai.
- Ứng dụng/query và phiên bản được đánh giá.
- Bộ lọc đầy đủ, kể cả lựa chọn mặc định và bộ lọc ẩn còn hiệu lực.
- Loại tiền, đơn vị hiển thị và cách đổi dấu.
- Kỳ/ngày chốt, mốc dữ liệu và thời điểm chạy.
- Vai trò và phạm vi dữ liệu của người chạy.
- Dòng/tổng kỳ vọng và chứng từ dùng để giải thích.

Ảnh chụp con số mà không có bộ lọc và ngữ cảnh không đủ để người khác tái hiện. Một biến thể đã lưu cũng cần được kiểm tra lại sau thay đổi nếu người dùng có thể sửa lựa chọn khi mở.

### 4.2. Kiểm tra ba tầng thay vì chỉ kiểm tra số tổng

1. **Tập dữ liệu:** các khóa nào được chọn, số dòng bao nhiêu, dòng ngoại lệ nào được giữ hoặc loại?
2. **Phép tính:** cộng theo dấu, đơn vị, loại tiền và kỳ như thế nào; số tổng có bằng tổng các phạm vi con hợp lệ không?
3. **Người sử dụng:** người đúng quyền có thấy đúng tập không; người ngoài phạm vi có bị chặn cả chi tiết lẫn tổng nhạy cảm không?

Nếu ứng dụng dùng một góc nhìn khác, chẳng hạn entry view so với general ledger view, cần so sánh theo quan hệ và ngữ nghĩa phù hợp, không ép số dòng hai góc nhìn phải bằng nhau vô điều kiện.

## 5. Sản phẩm mẫu: tìm báo cáo giải thích phát sinh doanh thu tháng 11

### 5.1. Câu hỏi và giả định của tình huống

Doanh nghiệp giả định cần giải thích **phát sinh ròng trên nhóm tài khoản doanh thu đã hạch toán**, không phải tổng hóa đơn Billing. Người kiểm soát cần xem theo công ty rồi truy đến dòng chứng từ.

Quy tắc của bài toán:

- Company code: 1000 và 2000.
- Ledger: 0L, giả định là ledger cần đánh giá trong hệ thống mẫu.
- Kỳ tài chính 11/2026; lịch trong tình huống trùng tháng dương lịch.
- Chỉ nhóm tài khoản doanh thu đã được người phụ trách kế toán xác nhận.
- Amount là số đã được chuẩn hóa theo góc nhìn kế toán: ghi Có doanh thu mang dấu âm, khoản giảm doanh thu ghi Nợ mang dấu dương.
- Tất cả dòng trong mẫu có cùng loại tiền VND; bảng rút gọn hiển thị **triệu VND**.
- Đầu ra trình bày doanh thu tăng là dương, do đó `phát sinh doanh thu = -SUM(signed_amount)` cho riêng tập tài khoản đã chốt.

Đây là bộ dữ kiện và phép thử giả lập, không khẳng định một tenant thật đã tồn tại ledger, tài khoản, role hoặc cấu hình như mô tả. Không dùng công thức đổi dấu này cho mọi tài khoản hay mọi nguồn SAP.

### 5.2. Dữ liệu đủ để phân biệt báo cáo đúng và báo cáo gần giống

| Khóa rút gọn | Công ty | Ledger | Ngày chứng từ | Ngày hạch toán | Kỳ | Signed amount | Giải thích |
|---|---|---|---|---|---|---:|---|
| JE-A1/1 | 1000 | 0L | 05/11/2026 | 05/11/2026 | 11 | −100 | Ghi nhận doanh thu |
| JE-A2/1 | 1000 | 0L | 12/11/2026 | 12/11/2026 | 11 | −60 | Ghi nhận doanh thu khác |
| JE-A3/1 | 1000 | 0L | 20/11/2026 | 20/11/2026 | 11 | +20 | Giảm doanh thu đã hạch toán |
| JE-B1/1 | 2000 | 0L | 18/11/2026 | 18/11/2026 | 11 | −80 | Ghi nhận doanh thu |
| JE-B2/1 | 2000 | 0L | 26/11/2026 | 26/11/2026 | 11 | +5 | Giảm doanh thu |
| JE-A4/1 | 1000 | 0L | 30/11/2026 | 02/12/2026 | 12 | +10 | Giảm doanh thu hạch toán kỳ sau |
| JE-L2/1 | 1000 | 2L | 29/11/2026 | 29/11/2026 | 11 | −15 | Dòng của ledger khác |

Khóa rút gọn chỉ để trình bày bài tập. Khi chạy thật phải giữ định danh đầy đủ của dòng theo nguồn, ledger và mô hình dữ liệu liên quan; không dùng chuỗi `JE-A1/1` như một khóa kỹ thuật đủ cho mọi hệ thống.

Số kiểm soát theo hợp đồng:

```text
Công ty 1000, kỳ 11, ledger 0L: signed = -100 - 60 + 20 = -140
Công ty 2000, kỳ 11, ledger 0L: signed = -80 + 5 = -75
Toàn phạm vi: 5 dòng được chọn, signed = -215
Phát sinh doanh thu trình bày: 140 + 75 = 215 triệu VND
```

JE-A4/1 không thuộc phát sinh kỳ 11 dù ngày chứng từ ở tháng 11. JE-L2/1 không thuộc ledger đã chọn. Nếu dùng ngày chứng từ tháng 11 và giữ 0L, số doanh thu thành 205; nếu bỏ lọc ledger nhưng giữ kỳ 11, số thành 230. Hai con số này là dấu hiệu sai phạm vi trong tình huống, không phải kết quả khác “cũng được”.

Giả sử signed balance đầu kỳ của nhóm tài khoản là −300 tại công ty 1000 và −200 tại công ty 2000. Signed balance cuối kỳ lần lượt là −440 và −275, tổng −715. Giá trị trình bày **715** là số dư/lũy kế theo giả định đó, không phải phát sinh tháng **215**. Không lấy các dòng số dư đầu kỳ này cộng vào bộ năm dòng phát sinh.

### 5.3. Danh sách ứng viên và lý do giữ hoặc loại

Tài liệu SAP mô tả **Display Line Items in General Ledger (F2217)** theo general ledger view và **Display G/L Account Balances (F0707A)** cho góc nhìn số dư, phát sinh Nợ/Có theo ledger, company code và kỳ. Chúng là ví dụ ứng viên có thật trong tài liệu tương ứng; vẫn phải kiểm tra lại đúng edition/release của hệ thống đang làm việc.

| Ứng viên | Lý do xem xét | Phép thử quyết định | Kết luận trong tình huống giả lập |
|---|---|---|---|
| F2217: Display Line Items in General Ledger | Cần bắt đầu từ dòng kế toán và nhóm theo công ty | Giữ đúng ledger, kỳ, nhóm tài khoản và loại tiền; đối chiếu năm khóa được chọn | Chọn làm màn hình kiểm tra chi tiết sau khi qua các ca thử |
| F0707A: Display G/L Account Balances | Cần kiểm tra Nợ/Có, số dư và phát sinh theo kỳ | Phân biệt cột phát sinh kỳ với số dư; thử truy sang chi tiết cùng ngữ cảnh | Giữ như ứng viên tổng hợp/đối soát hỗ trợ, không lấy số dư 715 thay phát sinh 215 |
| Một overview công nợ phải thu | Có chỉ tiêu tài chính và góc nhìn khách hàng | Đối tượng là khoản phải thu hay tài khoản doanh thu? | Loại cho câu hỏi này vì sai đối tượng đo, không kết luận ứng dụng đó kém |

Không loại F0707A chỉ vì tên có “Balances”: một ứng dụng số dư có thể cung cấp các cột phát sinh hữu ích. Điều cần loại là **cách dùng sai cột hoặc sai nghĩa**, không phải một từ trong tên ứng dụng.

Với F2217, tài liệu được dẫn phân biệt **tất cả dòng theo tiêu chí và khoảng posting date** với lựa chọn open/cleared theo key date cho tài khoản quản lý khoản mở. Case doanh thu này cần toàn bộ dòng thuộc hợp đồng, kể cả dòng giảm doanh thu; không lấy một biến thể chỉ giữ open items làm tập đối chiếu mặc định. Tài liệu cũng lưu ý F2217 không hiển thị balance carryforward. Vì vậy, không cộng hay ép khớp số dư chuyển sang bằng cách tạo thêm dòng phát sinh giả. Với F0707A, khả năng điều hướng tới F2217 còn phụ thuộc việc ứng dụng đích đã sẵn có trong landscape và quyền phù hợp; một link trong tài liệu chưa chứng minh đường đi thực tế đã hoạt động.

### 5.4. Hồ sơ quyết định bàn giao hoàn chỉnh

| Thuộc tính | Giá trị chốt trong ví dụ |
|---|---|
| Mã câu hỏi | Q-REV-M11 |
| Đầu ra chính | Danh sách phát sinh doanh thu kế toán kỳ 11, có nhóm theo công ty và khóa truy nguồn |
| Báo cáo chọn để kiểm tra | F2217, đúng phiên bản đã xác minh cho hệ thống giả lập |
| Lựa chọn được lưu | Ledger 0L; công ty 1000/2000; kỳ 11/2026 hoặc posting date tương đương theo lịch đã xác nhận; nhóm tài khoản doanh thu; toàn bộ dòng phù hợp thay vì chỉ open items; VND |
| Số kiểm soát | Năm khóa; signed −215; doanh thu 1000=140, 2000=75, tổng 215 |
| Báo cáo đối chiếu hỗ trợ | F0707A ở cột và phạm vi phù hợp; số dư đầu −500, phát sinh −215, cuối −715 |
| Dấu/đơn vị | Signed amount theo hợp đồng dữ liệu; trình bày doanh thu theo phép đổi dấu đã duyệt; triệu VND trong bài |
| Bằng chứng phải giữ | Điều kiện chạy, kết quả theo công ty, khóa mẫu, tài khoản chạy, ngữ cảnh điều hướng và kết quả ca thử |
| Người xác nhận nghiệp vụ | Chủ sở hữu chỉ tiêu doanh thu kế toán |
| Người xác nhận kỹ thuật/quyền | Nhóm phụ trách ứng dụng và nhóm phân quyền của hệ thống giả lập |
| Phần chưa được chứng minh | Hiệu năng dữ liệu lớn, kết nối hệ thống khác và dữ liệu Billing chưa ghi sổ; không nằm trong kết quả mẫu |
| Quyết định | Ưu tiên báo cáo chuẩn và biến thể được hỗ trợ cho phạm vi đã chứng minh; chưa cần tạo query mới chỉ để đổi tên cột |

Tên lựa chọn lưu ở đây là mô tả bàn giao, không phải một file cấu hình có thể import. Cách chọn kỳ, nhóm hoặc lưu biến thể phụ thuộc phiên bản ứng dụng thực tế.

Ba quyết định thiết kế quan trọng:

1. **Chọn từ đối tượng kế toán.** Câu hỏi được định nghĩa bằng doanh thu đã ghi sổ nên nhóm ứng viên G/L phù hợp hơn một biểu đồ bán hàng có tên giống yêu cầu.
2. **Tách kiểm tra phát sinh khỏi số dư.** Bộ năm dòng giúp chứng minh 215; quan hệ đầu −500 cộng phát sinh −215 bằng cuối −715 giúp phát hiện việc lấy nhầm 715. Hai phép thử bổ trợ, không thay thế nhau.
3. **Nghiệm thu đường truy nguồn trong cùng phạm vi.** Không chỉ nhìn tổng; người dùng phải giải thích được tác động −60 hoặc +20 của từng dòng và không thấy dòng công ty ngoài quyền khi điều hướng.

### 5.5. Bộ ca thử trước khi chấp nhận ứng viên

| Ca | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| FIT-01 | Chạy ledger 0L, kỳ 11 và hai công ty | Năm dòng được chọn, 140/75/215 theo hợp đồng |
| FIT-02 | Tìm JE-A4/1 trong kết quả kỳ 11 | Không được chọn; nếu chuyển kỳ 12 thì kiểm tra tác động của dòng này riêng |
| FIT-03 | Nguồn có thêm dòng ledger 2L trong cùng tháng | Không làm số 215 đổi thành 230 |
| FIT-04 | Chuyển sang màn hình số dư | Phân biệt rõ 715 với 215; không đổi nhãn “balance” thành “phát sinh” để nhận kết quả |
| FIT-05 | Truy từ tổng công ty 1000 tới chi tiết | Các dòng −100,−60,+20 giải thích signed −140 và doanh thu 140 |
| FIT-06 | Tài khoản U-1000 chỉ được công ty 1000 | Thấy 140 và chi tiết được phép; không thấy tổng 215 hoặc dòng của 2000 qua thao tác ngoài quyền |
| FIT-07 | U-ALL được hai công ty; U-0 không có quyền phù hợp | U-ALL thấy 215; U-0 không được truy cập dữ liệu nhạy cảm qua báo cáo, điều hướng hoặc export |
| FIT-08 | Mở lại biến thể, thay lựa chọn rồi quay về | Điều kiện chạy hiện rõ, kết quả tái hiện; một lựa chọn cũ không âm thầm giữ ledger hoặc ngày sai |

Các ca thử là kế hoạch nghiệm thu của tình huống, không phải tuyên bố đã chạy trên SAP thật. “Báo cáo có hỗ trợ export” cũng không tự chứng minh mọi yêu cầu kiểm soát xuất dữ liệu đã đáp ứng; phải kiểm tra theo vai trò và cơ chế được tổ chức áp dụng.

### 5.6. Ngoại lệ làm thay đổi kết luận lựa chọn

Sau khi chốt, người quản lý bổ sung yêu cầu: “Cần cùng màn hình có chi phí vận chuyển từ một hệ thống ngoài SAP để xem lợi nhuận theo hợp đồng.”

Đây không còn chỉ là lựa chọn layout của báo cáo doanh thu G/L. Cần xác nhận thêm nguồn ngoài, khóa hợp đồng, kỳ ghi nhận chi phí, tiền tệ và quyền. Giữ kết quả đã chứng minh cho Q-REV-M11, lập khoảng trống mới cho lợi nhuận và đánh giá phương án phù hợp; không tự nhận F2217 đã đáp ứng vì có thể export rồi nối một file bất kỳ.

Một ngoại lệ khác là công ty 2000 chuyển sang đồng tiền khác. Không giữ phép cộng 140 + 75 nếu hai số không còn cùng loại tiền. Phải tách loại tiền hoặc chốt quy tắc chuyển đổi, ngày/tỷ giá và đối soát trước khi nói rằng ứng viên vẫn trả đúng tổng chung.

## 6. Đóng hồ sơ mà không che phần chưa biết

Báo cáo phù hợp là một kết luận có phạm vi, không phải lời khẳng định “ứng dụng này làm được mọi báo cáo doanh thu”. Biên bản nên phân biệt:

- **Đã chứng minh:** bộ lọc, số liệu, phân bổ, quyền và điều hướng trong các ca thử đã hoàn thành.
- **Chưa thử:** khối lượng lớn, trường hợp tiền tệ khác, tổ chức khác, dữ liệu thiếu hoặc biến thể đặc thù.
- **Không thuộc câu hỏi:** kế hoạch nhập liệu, lưu snapshot lịch sử, tích hợp nguồn ngoài hoặc quy trình xử lý mới.
- **Không đáp ứng:** tiêu chí bắt buộc đã thử và thất bại, có bằng chứng cụ thể.

Khi không tìm được ứng viên, ghi rõ đã tìm theo phạm vi sản phẩm nào, nhóm ứng dụng nào và điều kiện cứng nào bị thiếu. “Không thấy trong tài khoản của tôi” không tương đương “SAP không cung cấp”. Ngược lại, một link thư viện cũng không đủ để giao người dùng sử dụng ngay.

Đầu ra hữu ích gồm phiếu câu hỏi, ma trận ứng viên, bằng chứng thử và quyết định có người xác nhận. Đây là cơ sở để nhóm triển khai ưu tiên dùng chuẩn trước khi đầu tư xây mới, đồng thời tránh tiết kiệm giả bằng cách dùng một báo cáo sai nghĩa.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn app theo tên gần nhất | Trộn doanh thu, Billing, tiền thu hoặc công nợ | Chốt đối tượng đo và công thức trước, rồi đọc mục đích/nguồn của ứng viên |
| Tra thư viện nhưng không giữ bộ lọc sản phẩm/release | Cam kết một app hoặc khả năng không đúng môi trường | Lưu định danh sản phẩm, phiên bản và tài liệu tương ứng trong từng dòng ứng viên |
| Không có tile nên kết luận phải xây mới | Bỏ qua nội dung chuẩn, quyền hoặc cấu hình còn thiếu | Phân biệt nội dung sản phẩm với nội dung đã triển khai và đã cấp cho người dùng |
| Tìm CDS view rồi coi như đã tìm được báo cáo chuẩn | Thiếu giao diện, ngữ nghĩa tiêu thụ hoặc kiểm soát | Tách hồ sơ app/query/view và xác nhận vai trò của từng đối tượng |
| So tổng 215 rồi bỏ kiểm tra từng công ty | Một phân bổ sai vẫn có thể giữ tổng đúng | So tập khóa và tổng theo từng chiều cần bàn giao, kể cả tài khoản hạn chế quyền |
| Lấy 715 số dư cuối kỳ để trả câu hỏi phát sinh 215 | Báo cáo nhìn hợp lý nhưng sai đối tượng thời gian | Chốt stock/flow, số dư đầu/cuối và cột phát sinh được dùng |
| Chạy bằng admin, điều hướng được là đạt | Người dùng thật thiếu quyền hoặc thấy quá phạm vi | Chạy bằng vai trò đại diện; thử cả trường hợp không được phép và luồng export |
| Chọn ứng viên mới chỉ vì cần đổi cách sắp cột | Tăng chi phí và trùng nội dung không cần thiết | Thử bộ lọc/biến thể/layout được hỗ trợ trước; chỉ lập gap khi đầu ra bắt buộc vẫn thiếu |

## 8. Bài thực hành

### Bài 1. Tách câu hỏi trước khi tìm ứng viên

Một nhóm thu nợ muốn “dashboard khách hàng”. Họ cần hai đầu ra: danh sách khoản quá hạn để ưu tiên gọi trong ngày và khả năng giải thích công nợ mở tại ngày 30/11 dù một khoản được thanh toán ngày 03/12. Nhóm chỉ được công ty 1000; tiền tệ VND.

Hãy viết hai phiếu câu hỏi ngắn với đối tượng, thời gian, hành động và quyền; nêu nhóm ứng viên cần xem xét và một bằng chứng còn thiếu trước khi chốt. Không cần khẳng định app cụ thể có trong tenant.

### Bài 2. Đánh giá ba kết quả gần giống

Với bộ dữ liệu ở case mẫu, ba lựa chọn cho kết quả: R-A có 140/75/tổng 215 và năm khóa kỳ 11 của ledger 0L; R-B có 155/75/tổng 230 vì thêm ledger 2L; R-C có 440/275/tổng 715 là số dư cuối kỳ trình bày dương. Cả ba mở được bằng U-ALL.

Lựa chọn nào trả lời Q-REV-M11? Nêu hai phép thử bổ sung chưa được chứng minh chỉ từ dữ kiện trên. Giải thích vì sao việc mở được cả ba không làm chúng tương đương.

### Bài 3. Tổng đúng nhưng báo cáo vẫn sai

Nguồn kiểm soát cho hai công ty là 140 và 75, tổng 215. Ứng viên trả 150 và 65, tổng 215; bộ lọc trên màn hình ghi ledger 0L/kỳ 11. U-1000 thấy 150 và có thể điều hướng sang một dòng thuộc công ty 2000.

Lập một biên bản ngắn gồm hai vấn đề độc lập, bằng chứng phải thu và quyết định nghiệm thu. Có được dùng số tổng đúng để chấp nhận có điều kiện ngay không?

### Bài 4. Chọn dùng chuẩn hay lập khoảng trống

Đã kiểm chứng một báo cáo G/L trả đúng phát sinh doanh thu theo công ty, kỳ và quyền. Người dùng yêu cầu thêm: đổi thứ tự cột, lưu bộ lọc công ty, và tính lợi nhuận theo hợp đồng bằng chi phí từ hệ thống vận tải ngoài SAP. Chưa có mapping khóa hợp đồng hoặc quy tắc ghi nhận chi phí.

Phân loại từng yêu cầu thành thử khả năng chuẩn/biến thể hoặc phân tích gap; viết quyết định bàn giao có phần giữ nguyên, phần chưa chấp nhận và ba thông tin cần xác nhận tiếp. Không tự hứa một công nghệ hay app mới sẽ đáp ứng.

## 9. Câu hỏi tự kiểm tra

1. Vì sao tên báo cáo có chữ “Revenue” chưa đủ để chọn cho chỉ tiêu doanh thu đã hạch toán?
2. Khác nhau giữa tìm một ứng dụng trong Fiori Apps Reference Library và tìm analytical query/CDS view là gì?
3. Nếu ứng dụng chỉ không xuất hiện trên trang launchpad của một người dùng, có đủ bằng chứng rằng hệ thống không có nội dung chuẩn không?
4. Khi nào báo cáo số dư vẫn có thể là một ứng viên cho câu hỏi về phát sinh trong kỳ?
5. Vì sao phép thử U-1000 và U-0 phải được tách khỏi phép thử số tổng bằng U-ALL?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu các bài thực hành</summary>

**Bài 1.** Hai phiếu phải tách thời gian và hành động, không gộp thành một nhãn “dashboard khách hàng”:

| Trường | Q-THU-NO-NGAY | Q-CONG-NO-3011 |
|---|---|---|
| Người dùng và hành động | Người thu nợ ưu tiên liên hệ các khoản quá hạn trong ngày chạy | Người kiểm soát giải thích khoản còn mở tại ngày chốt 30/11 |
| Đối tượng/chỉ tiêu | Khoản phải thu đủ điều kiện quá hạn; chốt quy tắc due date và số tiền dùng để ưu tiên | Khoản có ngày hạch toán đủ điều kiện đến 30/11 và chưa clearing tại key date theo quy tắc được duyệt |
| Thời gian | Ngày đánh giá hiện tại phải hiện rõ; không mặc định ngày chạy chính là ngày chốt lịch sử | Key date 30/11; khoản clearing ngày 03/12 vẫn được kiểm tra như khoản còn mở tại 30/11 |
| Quyền và tiền tệ | Chỉ công ty 1000, VND; chi tiết và điều hướng không mở sang công ty khác | Cùng phạm vi công ty 1000/VND; tổng và chứng từ lịch sử cũng phải giữ phạm vi này |
| Nhóm ứng viên | Overview/overdue receivables và đường tới khoản cần xử lý | Báo cáo hoặc line item có khả năng open-on-key-date đã được tài liệu release xác nhận |
| Bằng chứng còn thiếu | Ca thử due date/ngày đánh giá với role thu nợ, chứng minh khoản nào được đưa vào danh sách liên hệ | Ca thử trên đúng release và role với khoản clearing 03/12; so nguồn tại 30/11 và kiểm tra quyền âm tính |

Không dùng danh sách open hiện tại thay lịch sử 30/11: khoản đã clearing ngày 03/12 có thể biến mất khỏi danh sách hiện hành nhưng vẫn thuộc trạng thái tại ngày chốt đã cho. Hai phiếu này xác định câu hỏi để tìm ứng viên, chưa xác nhận một app cụ thể đã được tenant cung cấp.

**Bài 2.** R-A phù hợp số liệu và tập khóa của câu hỏi. R-B sai ledger, R-C sai đối tượng phát sinh so với số dư. Cần thử ít nhất quyền theo công ty và quyền âm tính; đồng thời kiểm tra điều hướng giữ đúng khóa/bộ lọc, loại tiền/dấu hoặc khả năng tái hiện biến thể. Mở được chỉ chứng minh một phần truy cập, không chứng minh công thức hay phạm vi dữ liệu.

**Bài 3.** Vấn đề số liệu: phân bổ công ty lệch +10/−10; cần danh sách khóa nguồn/đích và đóng góp từng dòng để tìm bộ lọc, mapping hoặc tính toán sai. Vấn đề quyền: U-1000 truy sang công ty 2000; cần bộ lọc điều hướng, danh tính người dùng và kết quả đọc/điều hướng để xác định lớp kiểm soát. Chưa nghiệm thu. Tổng 215 không bù được sai phân bổ và lộ phạm vi; phải sửa, chạy lại cả hai nhóm ca rồi mới chấp nhận phạm vi được chứng minh.

**Bài 4.** Đổi thứ tự cột và lưu bộ lọc được đưa vào danh sách thử tính năng chuẩn của đúng app/release; chưa chạy thì ghi chưa xác minh. Lợi nhuận có nguồn chi phí ngoài SAP là gap mới, không phải chỉ thêm một cột. Quyết định giữ báo cáo phát sinh doanh thu đã nghiệm thu; chưa nhận đầu ra lợi nhuận. Ba thông tin tiếp theo: khóa và mức chi tiết hợp đồng giữa hai nguồn; kỳ/cơ sở ghi nhận và tiền tệ chi phí; quyền, người xác nhận và bằng chứng đối soát nguồn ngoài. Có thể cần thêm ràng buộc lịch cập nhật trước khi chọn phương án.

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

1. Tên có thể nói về Billing, kế toán hoặc chỉ tiêu quản trị. Phải kiểm tra nguồn, trạng thái, thời gian, công thức và phạm vi; tên chỉ là từ khóa khám phá.
2. Thư viện ứng dụng phục vụ tìm app và thông tin triển khai; query/view thuộc lớp dữ liệu/phân tích. Một đối tượng nguồn tìm thấy chưa tự cung cấp đầy đủ trải nghiệm và kiểm soát của đầu ra cần bàn giao.
3. Không. Có thể thiếu quyền, nội dung triển khai hoặc cách tìm; cần kiểm tra danh mục đúng sản phẩm và ngữ cảnh hệ thống. Không được tự cấp quyền để làm cho phép thử “đạt”.
4. Khi nó cung cấp cột phát sinh Nợ/Có hoặc biến động kỳ đúng hợp đồng và có bằng chứng đối chiếu. Phải tách các cột đó khỏi số dư đầu/cuối hoặc lũy kế.
5. U-ALL có thể cho tổng đúng nhưng che việc lọc sai theo vai trò. U-1000 chứng minh phạm vi con, U-0 chứng minh từ chối ngoài quyền; phải thử cả chi tiết, tổng và các đường truy cập được yêu cầu.

</details>

## 11. Checklist trước khi chốt báo cáo chuẩn

- [ ] Câu hỏi nêu quyết định và người dùng cụ thể, không chỉ một tên dashboard.
- [ ] Đối tượng đo, công thức và quy tắc dấu đã được người có trách nhiệm xác nhận.
- [ ] Thời gian được phân biệt rõ: ngày chứng từ, ngày hạch toán, kỳ, key date hoặc ngày đến hạn.
- [ ] Phạm vi tổ chức, ledger, trạng thái và loại tiền được ghi đầy đủ.
- [ ] Danh sách ứng viên có định danh và nguồn tài liệu đúng sản phẩm/phiên bản.
- [ ] Đã phân biệt app, analytical query và CDS view, không suy khả năng từ tên.
- [ ] Có lý do giữ/loại từng ứng viên theo điều kiện cứng trước khi so sánh giao diện.
- [ ] Bộ chứng từ mẫu có trường hợp làm lộ khác biệt giữa các ứng viên.
- [ ] Đã đối chiếu tập khóa, tổng và phân bổ theo các chiều cần bàn giao.
- [ ] Vai trò đại diện, trường hợp không có quyền và điều hướng liên quan đã được kiểm thử.
- [ ] Lựa chọn/biến thể và bằng chứng đủ để người khác tái hiện kết quả trong phạm vi đã chốt.
- [ ] Biên bản tách rõ đã chứng minh, chưa thử, không thuộc phạm vi và khoảng trống thật.

## 12. Ghi nhớ

Ưu tiên dùng chuẩn là ưu tiên kiểm chứng nội dung có sẵn trước khi xây mới, không phải ưu tiên một màn hình gần giống bất chấp ngữ nghĩa. Một quyết định tốt chỉ ra **câu hỏi nào được trả lời, bằng số nào, từ tập chứng từ nào, cho người nào và với điều kiện chạy nào**.

## 13. Tài liệu tham khảo

Các nguồn sau là tài liệu SAP dùng để tra cứu phương pháp khám phá nội dung và phạm vi các ứng viên nêu trong bài. Chọn lại tài liệu đúng edition/release trước khi triển khai; bộ dữ liệu và biên bản mẫu ở trên là tình huống học tập.

1. [SAP Fiori Apps Reference Library — User Guide](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/5a8c8240cd43410ea3e3ea6cb901dab7.html): tra cách khám phá, lọc và xem thông tin triển khai của ứng dụng.
2. [SAP Fiori Apps Reference Library — Comparing Apps in Different Product Versions](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/b7e71dc537a74ea2b2d6e6c1783dbacb.html): kiểm tra thay đổi khả năng sử dụng và ứng viên kế nhiệm khi đổi phiên bản.
3. [SAP Learning — Exploring the pre-delivered apps of SAP S/4HANA embedded analytics](https://learning.sap.com/courses/discovering-sap-s-4hana-embedded-analytics/exploring-the-pre-delivered-apps-of-sap-s-4hana-embedded-analytics_a8c49b69-f2ae-40c5-a571-5924c90f3dc6): phân biệt khám phá ứng dụng với khám phá virtual data model.
4. [SAP Help — Query Browser](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6b356c79dea443c4bbeeaf0865e04207/3a24b854ee8f8d21e10000000a44176d.html): tra mục đích tìm và duyệt analytical queries trong phạm vi sản phẩm được mô tả, không áp hướng dẫn này cho mọi release.
5. [SAP Help — Display Line Items in General Ledger](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html): kiểm tra app F2217, general ledger view, lựa chọn dòng và lưu ý về số dư chuyển sang.
6. [SAP Help — Display G/L Account Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/7a0c8054747b053de10000000a441470.html): tra app F0707A, số dư/phát sinh theo ledger, công ty và kỳ, cùng khả năng đi đến dòng liên quan trong tài liệu tương ứng.
7. [SAP Help — Days Sales Outstanding: Calculation for a Specific Period](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/93553d58eaa89144e10000000a4450e5.html): xem ví dụ chính thức phân biệt khoản còn mở và doanh số theo kỳ trong KPI DSO; không suy công thức DSO thành công thức doanh thu của bài này.
