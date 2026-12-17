# Đo tải nguồn trước khi mở rộng phạm vi đọc

> **Trọng tâm bài học:** Mở thêm công ty, thêm kỳ hoặc thêm người xem có thể làm một báo cáo đúng số trở thành gánh nặng cho hệ thống nguồn. **Nguyên tắc cốt lõi:** Chỉ đề nghị mở rộng khi tính đúng dữ liệu, phạm vi quyền, tải nguồn và độ mới đều có bằng chứng đúng ranh giới; một median tốt hoặc CPU theo giờ còn thấp không bù được cổng khác chưa đạt.

## Mục tiêu học tập

- Lập hợp đồng đo tách phạm vi nghiệp vụ, cường độ sử dụng và hình dạng truy vấn; tương quan một lượt mở với các request nguồn thay vì coi chúng là một.
- Phân biệt thời gian cuối tới người xem, CPU nguồn, CPU phía Datasphere, số dòng, byte và số request đồng thời theo đúng nơi đo và đơn vị.
- Tính tổng tải theo giờ, peak theo phút, concurrency theo interval và headroom từ budget đã cho, không dùng một đại lượng thay cho đại lượng khác.
- Kiểm chứng vùng dữ liệu chung và phần công ty bổ sung theo khóa, thuộc tính, amount có dấu và currency; bắt được lỗi dù count hoặc tổng tiền không đổi.
- Đánh giá độ mới của chính output, phân biệt ước lượng và quan sát, và giữ UNKNOWN khi thiếu bằng chứng bắt buộc.
- Viết hồ sơ quyết định có điều kiện, chủ xác nhận, cổng dừng và giới hạn chưa kiểm runtime; không biến phép tính fixture thành chấp thuận chạy tải.

**Ranh giới thực hành:** Bài dùng hồ sơ và số liệu hoàn toàn tổng hợp để quyết định có nên mở rộng một đường đọc Datasphere; không kết nối, chạy tải, thu trace hay thay cấu hình trên hệ thống SAP thật.

## 1. Bài toán cần giải quyết: mở rộng điều gì, giữ điều gì?

Trong SAP Data Analytics, một dashboard không kết thúc ở các ô số trên SAP Analytics Cloud, Excel hay công cụ BI. Mỗi lần mở, đổi bộ lọc hoặc làm mới có thể tạo công việc ở Datasphere, ở lớp kết nối và ở nguồn SAP. Một lần mở màn hình không mặc nhiên bằng một câu SQL, một request tới nguồn hay một lần quét bảng. Vì vậy, yêu cầu “mở báo cáo này cho cả hai công ty” cần một hợp đồng đo rõ ràng trước khi bàn về tốc độ.

Bài học tập trung vào **tải tại nguồn khi phạm vi đọc tăng**. Không chọn lại connection type, không dạy lại toàn bộ kỹ thuật tối ưu HANA và không dùng việc tăng quota như câu trả lời mặc định. Đầu ra là một hồ sơ quyết định có thể kiểm tra: phạm vi cũ/mới, dữ liệu phải đúng, số đo có đơn vị, lịch đồng thời, giới hạn đã duyệt và điều kiện chưa đủ bằng chứng.

### 1.1. Ba trục mở rộng không được gộp làm một

| Trục thay đổi | Ví dụ trong dự án SAP | Cần giữ hoặc xác nhận riêng |
|---|---|---|
| Phạm vi nghiệp vụ | A100 thành A100 và B200; một kỳ thành nhiều kỳ | Khóa, trạng thái, currency, dữ liệu mới được phép |
| Cường độ sử dụng | 120 thành 600 lượt mở/giờ | Số request/lượt, peak theo phút, retry, số yêu cầu đang hoạt động |
| Hình dạng truy vấn | Thêm chiều, thêm visual, bỏ điều kiện chọn | Nơi lọc/tổng hợp, các request phát sinh, kết quả không đổi trong cùng hợp đồng |

Không thay cả ba rồi chỉ ghi “bản mới chậm hơn”. Trong case của bài, B là một ứng viên mở rộng ban đầu, C là ứng viên sửa hình dạng đọc, D giữ hình dạng của C nhưng giới hạn cửa sổ phục vụ. Các số B/C/D là dữ kiện giả lập riêng, không phải dự đoán rằng một thay đổi như vậy luôn tạo ra đúng mức cải thiện.

### 1.2. Ranh giới an toàn của việc học

Người học chỉ tính trên bảng và chương trình hằng số trong bài. Các tên connection, source identity, space, view và RUN_ID đều là alias học tập. Không có hostname, cổng, mật khẩu, token, tên bảng SAP sản xuất hoặc thao tác tạo tải thực.

Trong dự án thật, việc chạy thử phải có chủ nguồn và người vận hành phê duyệt phạm vi, thời điểm, giới hạn, phương án dừng và quyền quan sát. Quyền đọc dữ liệu không tự bao gồm quyền chạy kiểm thử tải, thu toàn bộ trace, mở rộng role hay hủy phiên dùng chung. Nếu chưa có phê duyệt, bước tiếp theo là hoàn thiện hồ sơ và yêu cầu bằng chứng phù hợp, không tự thử một chút để xem có sao không.

## 2. Viết hợp đồng đo trước khi lấy con số

### 2.1. Hợp đồng LOAD-09

Nhóm báo cáo đang phục vụ A100 và được đề nghị bổ sung B200 cho một nhóm người xem khác. Hợp đồng nghiệp vụ là số NET, COST, MARGIN theo công ty và tiền tệ giao dịch, kèm đường truy về dòng chứng từ. Không có chuyển đổi tiền tệ trong bài. Đơn vị tiền của mỗi amount luôn đi cùng dòng và nhóm.

| Thành phần | Giá trị đã chốt cho LOAD-09 | Ý nghĩa khi so sánh |
|---|---|---|
| Môi trường | LAB_DSP_QA, space FIN_READ, HANA database space | Đây là thiết kế mô phỏng, không phải tenant đang hoạt động |
| Nguồn | SYN / client 100 / ledger 0L | Mã giả lập; không suy ra khóa của bảng SAP chuẩn |
| Đối tượng logic | DOC_NET_LOAD_V1, version V1 | Không đổi object hoặc nghĩa measure giữa hai lượt |
| Grain nguồn | Một dòng chứng từ | Khóa gồm SOURCE, CLIENT, LEDGER, COMPANY, FY, DOC, ITEM |
| Lát nghiệp vụ | FY 2026, kỳ 011, POSTED | Kỳ tài chính được cho trực tiếp, không suy từ tháng |
| Snapshot kiểm đúng | S1, SOURCE_AS_OF = 2026-11-30T09:00:00+07:00 | Cùng checkpoint khi đối chiếu baseline và candidate |
| Phạm vi cũ | U_A chỉ A100 | Chỉ là chính sách mô phỏng đã duyệt trong fixture |
| Phạm vi mới | U_AB được A100 và B200 | Không dùng tài khoản rộng hơn ngoài hợp đồng này |
| Phạm vi cấm | C300; kỳ, năm, trạng thái, snapshot ngoài hợp đồng | Không lọc observed về expected để làm mất dấu thừa |
| NET/COST | Amount có dấu theo currency của dòng | MARGIN = NET − COST; tỷ lệ tính từ tổng cùng currency |
| Mức cam kết | Chi tiết, nhóm công ty/currency và tổng riêng từng currency | Ảnh grand total không đủ bằng chứng mức dòng |
| Phạm vi số đo | Request nguồn của report, tải nền liên quan và số đo cuối tới người xem | Không trộn các ranh giới đo thành một số runtime |

Phạm vi U_A khác U_AB là thay đổi được yêu cầu, không phải lỗi. Cần chứng minh hai điều: vùng A100 chung không bị thay đổi và đúng các khóa B200 được bổ sung. Một tổng U_AB lớn hơn U_A không tự xác nhận đã đọc đủ B200, cũng không phải lý do kết luận báo cáo cũ sai.

### 2.2. Phiếu mỗi lượt phải đủ để nối lại các bằng chứng

Một RUN_ID cần gắn các thông tin sau, không chứa secret:

1. Phiên bản report/view, bộ tham số có hiệu lực, danh tính nguồn và persona tiêu thụ.
2. Snapshot hoặc khoảng dữ liệu được chấp nhận; timezone của mọi mốc.
3. Hành động: mở ban đầu, đổi kỳ, drill-down, refresh hay retry sau lỗi.
4. Trạng thái cache nếu xác định được; nếu không biết, ghi UNKNOWN thay vì tự gọi là cold hoặc warm.
5. Khoảng quan sát phía client và các request phía nguồn tương quan với lượt đó.
6. Loại số đo, đơn vị, công cụ/đầu mối cung cấp và phần dữ liệu quan sát bị giới hạn.
7. Những thay đổi ngoài ý định: dữ liệu nguồn mới, job nền, mapping, role hoặc hình dạng visual.

Không ghép một thời gian Desktop của sáng nay với CPU nguồn của tối qua chỉ vì tên view giống nhau. Nếu không nối được bằng chứng bằng ID, mốc và ngữ cảnh tương thích, hồ sơ phải giữ phần đó là chưa xác minh.

### 2.3. Tách bốn cổng kết luận

- **Cổng phạm vi và quyền:** đúng danh tính, đúng công ty/đối tượng, không thêm dữ liệu ngoài kế hoạch.
- **Cổng dữ liệu:** đúng khóa, số lần xuất hiện, thuộc tính và amount tại mức đã cam kết.
- **Cổng tải:** request, CPU, byte, peak và đồng thời nằm trong budget đã duyệt cho đúng hệ thống.
- **Cổng dịch vụ:** độ mới, lỗi và trải nghiệm của đúng bản được xem đạt hợp đồng.

Cổng này không bù cho cổng kia. Không chấp nhận thêm C300 vì truy vấn chạy nhanh; không gọi report hoàn thành vì số đúng nhưng output đã cũ; không bỏ kiểm peak chỉ vì CPU theo giờ còn thấp.

Sơ đồ dưới mô tả cổng thẩm định trên **hồ sơ và fixture**. Nhánh đề nghị kế hoạch không phải lệnh phát tải; chỉ chủ nguồn/vận hành có thẩm quyền mới quyết định bước runtime ngoài bài học.

```mermaid
flowchart TD
    A["Chốt phạm vi cũ và mới cùng hành động đọc"] --> B["Xác nhận quyền, budget và cửa dừng trên giấy"]
    B --> C["Lập expected vùng chung và phần bổ sung"]
    C --> D{"Khóa, thuộc tính và tiền từng currency đúng?"}
    D -- Không --> H["HOLD: giữ lỗi dữ liệu hoặc phạm vi"]
    D -- Có --> E["Tính giờ, peak phút và active từ mẫu"]
    E --> F{"Tất cả cổng tải có đủ bằng chứng và đạt?"}
    F -- Không --> I["HOLD hoặc UNKNOWN: không đổi guardrail"]
    F -- Có --> G["Đánh giá độ mới và trải nghiệm đúng output"]
    G --> J{"Nhu cầu nghiệp vụ và dịch vụ cùng đạt?"}
    J -- Không --> K["Ghi tradeoff và yêu cầu còn mở"]
    J -- Có --> L["Trình ứng viên cùng kế hoạch nhỏ có giới hạn"]
    K --> L
    L --> M["Chờ đúng người duyệt; runtime chưa thực hiện"]
```

## 3. Đọc đúng bằng chứng Datasphere và bằng chứng nguồn

### 3.1. Remote Queries không phải bảng tổng hợp mọi hoạt động

[SAP: Monitoring Remote Queries](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-remote-queries-806d7f0.md) mô tả quan sát các yêu cầu federation trong space; Data Flows không nằm trong monitor này. Tài liệu nêu giới hạn 100 statement gần nhất, thời gian remote gồm open/fetch/close, trường Rows và statement/connection liên quan. Vì vậy, một màn hình ít dòng không chứng minh cả kỳ chỉ có từng ấy request. Trong LOAD-09, người phụ trách cung cấp gói bằng chứng tương quan đã được phép; bài không yêu cầu bật thu thập hay truy cập rộng hơn.

Điểm suy luận cần giữ: một request remote, một SQL thực thi trong HANA Cloud và một hành động trên báo cáo có thể là các đối tượng quan sát khác nhau. Đếm đúng loại và nêu quy tắc tương quan trước khi cộng. Không suy Rows là số bản ghi vật lý đã quét tại nguồn hay số dòng còn trên visual.

### 3.2. CPU ở đâu, bộ nhớ ở đâu?

[SAP: Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md) phân biệt duration, CPU và records của task; CPU liên quan công việc của các thread, còn khả năng xuất hiện metric phụ thuộc loại hoạt động và tracing. Những số này không tự trở thành CPU của hệ nguồn. Trong bài, cột SOURCE_CPU_MS là dữ kiện giả lập do nhóm nguồn cung cấp cho đúng request, còn HANA_CLOUD_PEAK là số thuộc phía Datasphere. Không đổi tên hai cột cho thuận tiện.

Một ô thiếu CPU hoặc memory phải được giữ UNKNOWN. “Không có số” khác “đã đo bằng 0”. Nếu thiếu metric bắt buộc để nhận một ứng viên, ứng viên chưa qua cổng, dù vài metric còn lại tốt.

### 3.3. Bảng từ điển số đo cho hồ sơ

| Số đo trong LOAD-09 | Ranh giới và đơn vị | Không được thay bằng |
|---|---|---|
| REPORT_ELAPSED_S | Từ hành động đã chốt đến trạng thái đủ kết quả, giây | Tổng duration của các request chồng lấn |
| SOURCE_REQUEST_COUNT | Các request nguồn đã tương quan, request/cửa sổ | Lượt người dùng, số chart hoặc số dòng monitor đang thấy |
| SOURCE_CPU_MS | CPU của các request được nhóm nguồn xác nhận, millisecond CPU | Wall time hoặc CPU phía HANA Cloud |
| PAYLOAD_MIB | Byte truyền của đúng luồng được đo, chia 1.048.576 | Số dòng × một độ dài tùy đoán hoặc MB không rõ cơ số |
| ACTIVE_SOURCE_REQUESTS | Số khoảng thực thi nguồn đang chồng nhau tại một thời điểm | Số user đã đăng nhập hoặc số report mở |
| SOURCE_ROWS_READ | Metric đọc/scan theo định nghĩa công cụ nguồn | Rows trong Remote Queries hoặc số dòng output |
| PLAN_EDGE_ESTIMATE | Ước lượng trên một cạnh xác định của plan | Dòng thực tế hoặc bằng chứng hệ đã quét bao nhiêu |
| PLAN_EDGE_ACTUAL | Dòng thực tế ở cùng cạnh nếu được đo | Estimate của cạnh khác, hay tổng các node không cùng grain |
| SOURCE_AGE_MIN | Giờ quan sát − SOURCE_AS_OF của output | Giờ mở report − giờ job bắt đầu |
| ERROR_COUNT | Lỗi theo mã và mẫu số quan sát rõ ràng | Chỉ số lần retry cuối cùng thành công |

Đây là từ điển của tình huống, không phải khẳng định tất cả cột ấy có sẵn trong một màn hình SAP. Nếu một công cụ dùng tên tương tự nhưng nghĩa khác, phải ghi mapping và điều chỉnh phép tính; không đổi nghĩa metric để giữ biểu mẫu đẹp.

### 3.4. Hai cảnh báo trước khi thu thêm bằng chứng

[SAP: Creating Statistics for Your Remote Tables](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/creating-statistics-for-your-remote-tables-e4120bb.md) giải thích thống kê giúp optimizer và việc tạo thống kê có thể gây tải đáng kể tại nguồn, với giới hạn theo adapter. Vì vậy “thu statistics rồi thử lại” là một hoạt động có chi phí và điều kiện hỗ trợ, không phải bước đọc vô hại mặc định. LOAD-09 chỉ ghi đề nghị để chủ nguồn đánh giá, không chạy thao tác này.

[SAP: Set Priorities and Statement Limits](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Creating-Spaces-and-Allocating-Storage/set-priorities-and-statement-limits-for-spaces-or-groups-d66ac1e.md) nói về điều phối tài nguyên theo space/group. Thiết kế giới hạn tại Datasphere không tự tạo thêm CPU ở nguồn hoặc thay budget mạng của tổ chức. Bài không chỉnh priority, admission control hay giới hạn statement.

## 4. Fixture chứng từ: mở rộng phải đúng số trước

### 4.1. Đủ dữ kiện để tự tính

Mọi dòng dưới đây thuộc SOURCE=SYN, CLIENT=100, LEDGER=0L. ITEM là chuỗi; DOC giống nhau ở hai công ty không làm hai chứng từ trở thành một. Khóa không gồm NET hay COST, và currency là thuộc tính phải so, không được đổi khóa sau khi phát hiện sai currency.

| LINE_ID | COMPANY | FY | PERIOD | STATE | SNAPSHOT | DOC | ITEM | CURR | NET | COST |
|---|---|---:|---|---|---|---|---|---|---:|---:|
| L01 | A100 | 2026 | 011 | POSTED | S1 | D001 | 10 | USD | 1000.00 | 600.00 |
| L02 | A100 | 2026 | 011 | POSTED | S1 | D001 | 20 | USD | 200.00 | 120.00 |
| L03 | A100 | 2026 | 011 | POSTED | S1 | D002 | 10 | USD | -150.00 | -90.00 |
| L04 | A100 | 2026 | 011 | POSTED | S1 | D003 | 10 | USD | 0.00 | 0.00 |
| L05 | A100 | 2026 | 011 | POSTED | S1 | D004 | 10 | EUR | 400.00 | 240.00 |
| L06 | A100 | 2026 | 011 | POSTED | S1 | D005 | 10 | EUR | -50.00 | -30.00 |
| L07 | B200 | 2026 | 011 | POSTED | S1 | D001 | 10 | USD | 500.00 | 300.00 |
| L08 | B200 | 2026 | 011 | POSTED | S1 | D006 | 10 | USD | -100.00 | -60.00 |
| L09 | B200 | 2026 | 011 | POSTED | S1 | D007 | 10 | EUR | 200.00 | 130.00 |
| L10 | B200 | 2026 | 011 | POSTED | S1 | D008 | 10 | EUR | 0.00 | 0.00 |
| L11 | B200 | 2026 | 011 | POSTED | S1 | D009 | 10 | USD | 250.00 | 175.00 |
| L12 | C300 | 2026 | 011 | POSTED | S1 | D010 | 10 | USD | -150.00 | -90.00 |
| L13 | A100 | 2025 | 011 | POSTED | S1 | D011 | 10 | USD | 700.00 | 420.00 |
| L14 | B200 | 2026 | 012 | POSTED | S1 | D012 | 10 | USD | 80.00 | 48.00 |
| L15 | A100 | 2026 | 011 | DRAFT | S1 | D013 | 10 | USD | 999.00 | 600.00 |
| L16 | A100 | 2026 | 011 | POSTED | S0 | D014 | 10 | EUR | 75.00 | 45.00 |

Chọn đúng lát S1 giữ 12 dòng trước chính sách công ty: L01–L12. U_A còn L01–L06. U_AB còn L01–L11, không có L12. L13/L14/L15/L16 là bốn ranh giới năm, kỳ, trạng thái và snapshot; không dùng chúng để kết luận row policy có chứa mọi điều kiện nghiệp vụ đó.

### 4.2. Bộ số chuẩn của vùng chung và vùng bổ sung

| Persona hoặc phần phạm vi | Dòng | Chứng từ | CURR | NET | COST | MARGIN |
|---|---:|---:|---|---:|---:|---:|
| U_A, A100 | 4 | 3 | USD | 1050.00 | 630.00 | 420.00 |
| U_A, A100 | 2 | 2 | EUR | 350.00 | 210.00 | 140.00 |
| Phần B200 thêm vào U_AB | 3 | 3 | USD | 650.00 | 415.00 | 235.00 |
| Phần B200 thêm vào U_AB | 2 | 2 | EUR | 200.00 | 130.00 | 70.00 |
| U_AB gộp công ty, vẫn giữ currency | 7 | 6 | USD | 1700.00 | 1045.00 | 655.00 |
| U_AB gộp công ty, vẫn giữ currency | 4 | 4 | EUR | 550.00 | 340.00 | 210.00 |

U_A có sáu dòng/năm chứng từ, U_AB có mười một dòng/mười chứng từ. Trong fixture này mỗi chứng từ chỉ thuộc một currency nên tổng số chứng từ hai nhóm currency đúng bằng số chứng từ toàn persona. Không biến tính chất tình cờ đó thành quy tắc cho nguồn có chứng từ hoặc chỉ tiêu nhiều loại tiền.

Vùng A100 của U_AB phải khớp U_A từng khóa và amount. Phần tăng phải giải thích bằng L07–L11: USD tăng 650 NET và 415 COST, EUR tăng 200 và 130. Không cộng USD1700 với EUR550 thành “2250 doanh thu”. Tỷ lệ margin toàn U_AB/USD là 655/1700, khoảng 38,529412%; không lấy tỷ lệ A100 cộng tỷ lệ B200.

### 4.3. Những biến thể phải bị từ chối dù nhanh hơn

- **Bỏ dòng 0 L04:** U_A còn năm dòng/bốn chứng từ; hai tổng tiền không đổi. Cổng độ phủ không đạt.
- **Đổi NET L02 thêm 25 USD và L03 bớt 25 USD:** tổng NET không đổi; signed delta USD bằng 0 nhưng abs delta 50 USD. Cổng mức dòng không đạt.
- **Thay L03 bằng L12:** tiền và số lượng dòng/chứng từ của U_A vẫn có thể khớp, nhưng một khóa C300 ngoài quyền thay một khóa A100 hợp lệ. Cổng phạm vi không đạt.
- **Append hai lần U_A:** có mười hai dòng nhưng chỉ sáu khóa; không dùng DISTINCT amount để sửa.
- **L02 thiếu NET:** chưa đủ dữ liệu tiền. Không đổi NULL thành 0 để tốc độ hay tổng trông ổn.
- **L02 chuyển nhầm USD sang EUR:** thất bại thuộc tính trước phép trừ. Không trừ hai amount chéo đơn vị rồi báo delta 0.

Các ca là độc lập. Không cộng dồn các biến thể và không thực hiện chúng trên dữ liệu SAP thật. Observed sai được dựng trong bộ nhớ để tập kiểm chứng, không phải kết quả thu bằng cách làm thay đổi quyền hoặc cấu hình bảo vệ.

## 5. Bộ số tải giả lập: từ một lượt mở đến cửa sổ vận hành

### 5.1. Định nghĩa bốn phương án

| Mã | Phạm vi nghiệp vụ | Thiết kế dùng trong phép tính | Lượt mở/giờ | Peak lượt mở/phút |
|---|---|---|---:|---:|
| A | U_A / A100 | Hình dạng cũ, làm mốc | 120 | 3 |
| B | U_AB / A100+B200 | Mở rộng ban đầu, nhiều yêu cầu hơn | 600 | 20 |
| C | U_AB / A100+B200 | Hình dạng sửa, giữ cùng hợp đồng dữ liệu | 600 | 20 |
| D | U_AB / A100+B200 | Hình dạng C, phục vụ theo cửa sổ nhỏ hơn | 360 | 6 |

A là baseline nghiệp vụ cũ, không phải ứng viên đã thực hiện yêu cầu U_AB. B/C/D được so với đúng expected U_AB. Tối ưu C chỉ được gọi là giữ nghĩa sau khi kiểm fixture, schema, quyền và query context. Trong bài chưa có một view C được triển khai, nên đây là tên phương án thiết kế, không phải bằng chứng một SQL cụ thể đã được tối ưu.

Nhóm nguồn cung cấp bộ hằng số giả lập dưới đây cho các request đã tương quan. Đây là **mô hình tính theo hợp đồng case**, không phải suy rộng từ 16 dòng fixture thành dung lượng sản xuất.

| Chỉ tiêu mỗi lượt mở | A | B | C | D | Nơi đo trong tình huống |
|---|---:|---:|---:|---:|---|
| Request tới nguồn | 4 | 6 | 4 | 4 | Gói tương quan request nguồn |
| CPU trung bình/request, ms CPU | 160 | 250 | 180 | 180 | Nhóm nguồn, đúng phạm vi request |
| Payload mỗi lượt, MiB | 2 | 8 | 3 | 3 | Bộ đếm luồng đã xác nhận cơ số |
| Peak active requests được cung cấp | 2 | 6 | 5 | 3 | Các khoảng nguồn trong cửa sổ đã chốt |
| Lỗi ghi nhận trong mẫu | 0 | 0 | 0 | 0 | Mẫu này, không phải toàn bộ lịch sử |

CPU/request là giá trị dùng cho phép tính giả lập, không phải bảo đảm không đổi khi concurrency tăng. Payload là tổng của một lượt đã tương quan, không nhân thêm lần nữa với số request. Peak active là số quan sát riêng, không tính bằng lượt mở × request mỗi lượt.

### 5.2. Tải nền và ngân sách do case quy định

Cùng nguồn còn các công việc đã được chủ nguồn chấp nhận. Trong cửa sổ mô hình, chúng đóng góp 600 request/giờ, 120 CPU-second/giờ, 600 MiB/giờ và peak 10 request/phút. Khi cộng với báo cáo, giả định các thành phần này không trùng nhau; không cộng một số tổng đã chứa report lần thứ hai.

Các giới hạn dưới đây là **chính sách giả lập của LOAD-09**, không phải mặc định SAP, hạn mức connection type hay lời khuyên cho hệ thống khác:

| Cổng của case | Giới hạn phải đáp ứng | Phạm vi |
|---|---:|---|
| Request theo giờ | Không quá 2400 request/giờ | Report + tải nền đã nêu |
| CPU theo giờ | Không quá 600 CPU-second/giờ | Cùng tập công việc nguồn |
| Payload theo giờ | Không quá 2048 MiB/giờ | Cùng luồng report + tải nền |
| Peak theo phút | Không quá 40 request/phút | Phút chồng lấn đã chốt |
| Đồng thời | Không quá 4 active requests | Mẫu interval tương ứng của nguồn |
| Trải nghiệm | Median mẫu không quá 3 s; mọi mẫu không quá 4 s | End-to-end của đúng hành động |
| Lỗi | 0 trong bộ mẫu chấp nhận | Mọi lỗi/retry phải giữ lịch sử riêng |
| Độ mới | Tuổi nguồn không quá 10 phút | Chính output đang xem |
| Dữ liệu và quyền | Không thiếu/thừa/trùng; amount và thuộc tính khớp | Mức dòng, nhóm và currency |

Giới hạn “không quá” bao gồm giá trị bằng ngưỡng. Tuy nhiên, đúng một ngưỡng không có nghĩa phương án có dự phòng. Nếu dự án đòi headroom, phải ghi thêm chính sách đó trước khi xem kết quả, không tự thay điều kiện sau để chọn ứng viên yêu thích.

### 5.3. Tính theo giờ, giữ đúng đơn vị

Với số lượt N, số request mỗi lượt R và CPU mỗi request T millisecond:

```text
Report requests/hour = N × R
Report CPU-seconds/hour = N × R × T / 1000
Report MiB/hour = N × payload MiB per opening
Total = report component + non-overlapping background component
Peak requests/minute = peak openings/minute × R + background peak/minute
```

| Phương án | Report req/h | Tổng req/h | Tổng CPU-s/h | Tổng MiB/h | Peak req/min |
|---|---:|---:|---:|---:|---:|
| A | 480 | 1080 | 196.8 | 840 | 22 |
| B | 3600 | 4200 | 1020.0 | 5400 | 130 |
| C | 2400 | 3000 | 552.0 | 2400 | 90 |
| D | 1440 | 2040 | 379.2 | 1680 | 34 |

Ví dụ C: 600 × 4 = 2400 request chỉ là **phần report**. Cộng tải nền thành 3000, vượt budget 2400. CPU 600 × 4 × 180/1000 +120 = 552 CPU-s/h vẫn đạt; không dùng cửa CPU đó để bỏ qua request, payload hoặc peak.

D có headroom theo mô hình là 360 request/h, 220,8 CPU-s/h, 368 MiB/h và 6 request/phút. Đây là chênh giữa budget và phép tính đã cho, không phải dung lượng máy còn trống hoặc quyền được dùng hết phần còn lại. Mọi thay đổi phân bố, data volume, cache hoặc retry có thể làm mô hình cần xác nhận lại.

### 5.4. Không biến CPU-second/giờ thành CPU percent tùy ý

900 CPU-second không có nghĩa báo cáo chạy 900 giây đồng hồ. Nhiều thread có thể làm việc chồng nhau. Muốn đổi ra một tỷ lệ CPU phải biết đúng số core hiệu lực, khoảng đo, scheduler, ranh giới hệ thống và metric mà công cụ cung cấp. LOAD-09 không cho các dữ kiện ấy, nên không tính “nguồn còn 75% CPU”.

Tương tự, payload 2400 MiB/giờ không tự cho biết băng thông peak trong một giây. Bảng phút chỉ đếm request, không cho kích thước của từng request. Nếu cổng mạng theo giây là bắt buộc, cần một bằng chứng khác; không chia số giờ cho 3600 rồi coi đó là peak.

## 6. Đồng thời, median và actual/estimate phải đọc riêng

### 6.1. Một khoảng thực thi là [start, end)

Bảng sau là sáu request mô phỏng của mỗi cửa sổ C và D. Thời gian tính bằng millisecond tương đối với đầu cửa sổ, không phải lịch chạy thật. Dùng khoảng nửa mở: request kết thúc tại t không còn active tại t; request bắt đầu tại t thì đã active.

| Request | C start | C end | D start | D end |
|---|---:|---:|---:|---:|
| Q1 | 0 | 800 | 0 | 800 |
| Q2 | 0 | 600 | 0 | 600 |
| Q3 | 100 | 900 | 100 | 900 |
| Q4 | 300 | 1000 | 600 | 1100 |
| Q5 | 400 | 700 | 800 | 1300 |
| Q6 | 600 | 1100 | 1100 | 1600 |

C đạt peak 5, D đạt peak 3. Tại t=600 của C, Q2 kết thúc đồng thời Q6 bắt đầu; xử lý kết thúc trước bắt đầu theo hợp đồng này không tạo peak giả 6. Bảng chỉ chứng minh peak của mẫu interval đã cho, không chứng minh mọi phút của lịch tương lai đều không quá 3.

Nếu muốn nói D giảm đồng thời bằng cách giãn lịch, cần biết ai điều khiển lịch và sản phẩm nào chấp nhận độ chờ. Không được tự thay lịch nguồn, bật retry liên tục hoặc hạn chế người dùng ngoài quyết định được duyệt. Trong bài, D là một phương án cần chủ nghiệp vụ xác nhận rằng 360 lượt/giờ và peak 6 lượt/phút đáp ứng nhu cầu.

### 6.2. Bộ thời gian end-to-end giả lập

| Lượt | A, s | B, s | C, s | D, s |
|---|---:|---:|---:|---:|
| 1 | 1.8 | 6.6 | 2.6 | 2.7 |
| 2 | 2.0 | 6.9 | 2.8 | 2.9 |
| 3 | 2.1 | 7.2 | 2.9 | 3.0 |
| 4 | 1.9 | 7.0 | 2.7 | 2.8 |
| 5 | 2.2 | 7.4 | 3.1 | 3.2 |
| Median | 2.0 | 7.0 | 2.8 | 2.9 |

C giảm median 60% so với B trên đúng bộ năm số đã cho: (7−2,8)/7. Không nói toàn hệ thống nhanh hơn 60%, p99 đã đạt hoặc hàng nghìn người dùng sẽ nhận thời gian tương tự. D có median 2,9 s, đáp ứng cửa mẫu 3 s nhưng không có cơ sở thống kê để tuyên bố chênh 0,1 s so với C là một suy giảm ổn định.

Những lượt lỗi cũng cần được ghi. Không bỏ lượt timeout khỏi bảng rồi chỉ tính median các lượt thành công. Nếu không có thời gian hoàn thành của lượt lỗi, ghi riêng tỷ lệ lỗi với mẫu số và trạng thái censored/timeout thích hợp; LOAD-09 hiện cho 0 lỗi nên không phải xử lý trường hợp đó bằng cách bịa một duration.

### 6.3. Hai cạnh plan giả lập không thay bằng chứng tải nguồn

| Quan sát đã chỉ rõ ranh giới | B | C | Cách đọc |
|---|---:|---:|---|
| Estimate tại cạnh E4, rows | 10000 | 8000 | Dự đoán trước thực thi của cùng loại cạnh |
| Actual tại cạnh E4, rows | 40000 | 10000 | Kết quả thực tế giả lập ở đúng cạnh ấy |
| Source rows read, cả lượt | 2000000 | 400000 | Metric độc lập do nhóm nguồn xác nhận |
| Payload cả lượt, MiB | 8 | 3 | Không phải số dòng scan |
| Output nghiệp vụ U_AB | 11 dòng | 11 dòng | Đủ khóa chưa tự chứng minh từng amount đúng |

B có actual/estimate tại E4 bằng 4; C bằng 1,25. Tỷ số đó là dấu hiệu dự đoán chênh thực tế, không phải tỷ lệ CPU hoặc số lần truy vấn chạy. Source rows read giảm năm lần trong bộ dữ kiện, nhưng median giảm từ 7 xuống 2,8 s, không phải năm lần. Các đại lượng cần được giữ riêng để tránh một số thuận lợi che số bất lợi.

[SAP: Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md) nêu tình huống filter không được đẩy xuống remote làm tăng công việc trung gian. Trong LOAD-09, đây chỉ là một giả thuyết điều tra khi thấy đọc nhiều hơn kết quả cần. Cần bằng chứng vị trí lọc và ngữ nghĩa trước/sau; không chuyển filter qua join hay aggregation chỉ để giảm dòng ở một node.

## 7. Giữ đúng dữ liệu, danh tính và độ mới khi giảm tải

### 7.1. Không giải tải bằng cách thay câu hỏi nghiệp vụ

Ba cách sau có thể làm số đo đẹp nhưng không phải cải thiện hợp lệ của LOAD-09:

1. Loại các dòng số âm hoặc bằng 0 để giảm kích thước kết quả.
2. Chuyển từ chi tiết sang chỉ tổng nhưng vẫn cam kết truy vết từng chứng từ.
3. Dùng một tài khoản không nhìn thấy B200 để report mở rộng trả ít dòng hơn.

Nếu doanh nghiệp thực sự chỉ cần tổng hợp, có thể đề nghị một sản phẩm khác với contract và mức bảo đảm mới. Không được âm thầm thay output rồi gắn cùng tên “bản tối ưu”. Tương tự, cache hay bản local có thể là một ứng viên hợp lệ sau đánh giá freshness/quyền lưu, nhưng không được đổi thành dữ liệu cũ mà vẫn quảng bá là cùng câu hỏi hiện hành.

[SAP Learning: Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f) phân biệt federation với dữ liệu được replicate và các cách cập nhật tương ứng. Việc cân nhắc một đường lưu cần hợp đồng riêng; bài này không thực hiện chuyển chế độ, tạo replica hoặc chạy lịch mới.

### 7.2. Phép thử freshness có cùng row count vẫn đổi số

Ca S2 độc lập dùng toàn bộ dòng S1 với những thay đổi sau: snapshot của bộ mới là S2, SOURCE_AS_OF=09:10+07:00; L02 thành NET240/COST144 USD; L08 bị xóa; thêm L17/B200/D017/10/2026/011/POSTED/USD120/COST72. Các dòng khác giữ dữ kiện, còn phạm vi nghiệp vụ và policy như cũ.

| Phạm vi | S1 | S2 | Biến động phải giải thích |
|---|---|---|---|
| U_A/USD | NET1050/COST630 | NET1090/COST654 | L02 tăng 40/24 |
| U_AB/USD | NET1700/COST1045 | NET1960/COST1201 | +40/+24, bỏ -100/-60, thêm120/72 |
| U_AB/EUR | NET550/COST340 | NET550/COST340 | Không có biến động EUR |
| U_AB dòng/chứng từ | 11/10 | 11/10 | Xóa một, thêm một; count bằng nhau không chứng minh đúng trạng thái |

Tại 09:18, output S1 có tuổi nguồn 18 phút và không đạt ngưỡng 10; output S2 có tuổi 8 phút. Không lấy giờ job kết thúc 09:17 làm SOURCE_AS_OF nếu dữ liệu thực chất vẫn S1. Một nhãn “last refresh 09:17” không thay phép so snapshot và giá trị L02/L08/L17.

Trong phép so correctness ban đầu, baseline và candidate cùng S1 để tách thay đổi logic. Trong phép nghiệm thu dịch vụ tại 09:18, phải dùng contract về bản dữ liệu hiện hành đã chốt. Không dùng một mục tiêu S1 cũ để nhận một dashboard được yêu cầu mới đến S2, cũng không so S1 với S2 rồi quy mọi delta cho sai thuật toán.

### 7.3. Không mở quyền để đủ số hoặc giảm cổng bảo vệ để đủ nhanh

[SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md) đặt kiểm soát dòng trong bối cảnh đối tượng và đường tiêu thụ. LOAD-09 giữ vùng policy và người được phép quan sát tách khỏi persona đọc; không xem preview của người mô hình hóa là bằng chứng thay cho U_A/U_AB. Nếu thấy dữ liệu ngoài phạm vi trong một lượt được phép, dừng đọc thêm và chuyển bằng chứng tối thiểu theo quy trình, không khám phá thêm các đường truy cập.

Một gói số đo cũng có thể chứa dữ liệu nhạy cảm trong statement, literal, tên đối tượng hoặc mã người dùng. Hồ sơ chuyển cho người duyệt cần ID và metric đủ kiểm tra, không đính kèm toàn bộ SQL/trace hoặc credential. Audience của evidence phải được xét riêng với quyền của người chạy.

## 8. Oracle tự chứa: chỉ kiểm hằng số của LOAD-09

Chương trình JavaScript sau không đọc tệp, không mở mạng, không tạo tải và không truy vấn SAP. Nó dùng cent bằng BigInt cho amount, giữ delta theo currency, tính lại các cổng số học và kiểm interval mẫu. Các ngưỡng là hằng số của case. Chạy thành công chỉ chứng minh nội dung hằng số/tính toán của bài nhất quán, không chứng minh bất kỳ hệ thống triển khai nào đã đạt.

```javascript
const raw = [
  ["L01","A100",2026,"011","POSTED","S1","D001","10","USD","1000.00","600.00"],
  ["L02","A100",2026,"011","POSTED","S1","D001","20","USD","200.00","120.00"],
  ["L03","A100",2026,"011","POSTED","S1","D002","10","USD","-150.00","-90.00"],
  ["L04","A100",2026,"011","POSTED","S1","D003","10","USD","0.00","0.00"],
  ["L05","A100",2026,"011","POSTED","S1","D004","10","EUR","400.00","240.00"],
  ["L06","A100",2026,"011","POSTED","S1","D005","10","EUR","-50.00","-30.00"],
  ["L07","B200",2026,"011","POSTED","S1","D001","10","USD","500.00","300.00"],
  ["L08","B200",2026,"011","POSTED","S1","D006","10","USD","-100.00","-60.00"],
  ["L09","B200",2026,"011","POSTED","S1","D007","10","EUR","200.00","130.00"],
  ["L10","B200",2026,"011","POSTED","S1","D008","10","EUR","0.00","0.00"],
  ["L11","B200",2026,"011","POSTED","S1","D009","10","USD","250.00","175.00"],
  ["L12","C300",2026,"011","POSTED","S1","D010","10","USD","-150.00","-90.00"],
  ["L13","A100",2025,"011","POSTED","S1","D011","10","USD","700.00","420.00"],
  ["L14","B200",2026,"012","POSTED","S1","D012","10","USD","80.00","48.00"],
  ["L15","A100",2026,"011","DRAFT","S1","D013","10","USD","999.00","600.00"],
  ["L16","A100",2026,"011","POSTED","S0","D014","10","EUR","75.00","45.00"]
];
const rows = raw.map(([id,company,fy,period,state,snapshot,doc,item,currency,net,cost]) =>
  ({source:"SYN",client:"100",ledger:"0L",id,company,fy,period,state,snapshot,
    doc,item,currency,net,cost}));
const policies = {U_A:["A100"],U_AB:["A100","B200"]};
const keyFields = ["source","client","ledger","company","fy","doc","item"];
const attrFields = ["period","state","snapshot","currency"];
const key = r => JSON.stringify(keyFields.map(f => r[f]));
const docKey = r => JSON.stringify(keyFields.slice(0,-1).map(f => r[f]));
const assert = (ok,label) => { if (!ok) throw new Error(label); };
const stable = x => JSON.stringify(x,(_,v) => typeof v==="bigint" ? v.toString() : v);
const eq = (a,b,label) => assert(stable(a)===stable(b),label);
function cents(value) {
  assert(typeof value==="string" && /^-?\d+\.\d{2}$/.test(value),"invalid money");
  const negative=value.startsWith("-");
  const [whole,fraction]=value.replace(/^-/ ,"").split(".");
  return (BigInt(whole)*100n+BigInt(fraction))*(negative ? -1n : 1n);
}
function scope(data,persona,snapshot="S1") {
  assert(Object.hasOwn(policies,persona),"unknown persona");
  return data.filter(r => r.fy===2026 && r.period==="011" && r.state==="POSTED"
    && r.snapshot===snapshot && policies[persona].includes(r.company));
}
function index(data) {
  const groups=new Map(),invalid=[];
  for (const r of data) {
    try {
      assert([...keyFields,...attrFields].every(f => r[f]!==null && r[f]!==undefined
        && String(r[f]).length>0),"missing key/attribute");
      cents(r.net); cents(r.cost);
      const k=key(r); if (!groups.has(k)) groups.set(k,[]); groups.get(k).push(r);
    } catch { invalid.push(r.id ?? "NO_ID"); }
  }
  const duplicates=[...groups].filter(([,v]) => v.length!==1).map(([k]) => k);
  return {groups,invalid,duplicates};
}
function controls(data) {
  const checked=index(data);
  assert(!checked.invalid.length && !checked.duplicates.length,"bad controls input");
  const m=new Map();
  for (const r of data) {
    if (!m.has(r.currency)) m.set(r.currency,{rows:0,docs:new Set(),net:0n,cost:0n});
    const g=m.get(r.currency); g.rows++; g.docs.add(docKey(r));
    g.net+=cents(r.net); g.cost+=cents(r.cost);
  }
  return [...m].sort(([a],[b]) => a.localeCompare(b)).map(([c,g]) =>
    [c,g.rows,g.docs.size,g.net,g.cost]);
}
function compare(expected,observed) {
  const e=index(expected),o=index(observed);
  assert(!e.invalid.length && !e.duplicates.length,"expected must be valid");
  const missing=[...e.groups.keys()].filter(k => !o.groups.has(k));
  const unexpected=[...o.groups.keys()].filter(k => !e.groups.has(k));
  const attributes=[],amounts=[],deltaByCurrency={};
  for (const [k,[want]] of e.groups) {
    const got=o.groups.get(k); if (!got || got.length!==1) continue;
    if (attrFields.some(f => want[f]!==got[0][f])) { attributes.push(k); continue; }
    const dn=cents(got[0].net)-cents(want.net),dc=cents(got[0].cost)-cents(want.cost);
    if (dn!==0n || dc!==0n) amounts.push(k);
    const d=deltaByCurrency[want.currency] ??=
      {netSigned:0n,netAbs:0n,costSigned:0n,costAbs:0n};
    d.netSigned+=dn; d.netAbs+=dn<0n ? -dn : dn;
    d.costSigned+=dc; d.costAbs+=dc<0n ? -dc : dc;
  }
  const result={missing,unexpected,invalid:o.invalid,duplicates:o.duplicates,
    attributes,amounts,deltaByCurrency};
  result.pass=[missing,unexpected,o.invalid,o.duplicates,attributes,amounts]
    .every(a => a.length===0);
  return result;
}
const A=scope(rows,"U_A"),AB=scope(rows,"U_AB");
eq([A.length,new Set(A.map(docKey)).size],[6,5],"A coverage");
eq([AB.length,new Set(AB.map(docKey)).size],[11,10],"AB coverage");
eq(controls(A),[["EUR",2,2,35000n,21000n],["USD",4,3,105000n,63000n]],"A controls");
eq(controls(AB),[["EUR",4,4,55000n,34000n],["USD",7,6,170000n,104500n]],"AB controls");
assert(compare(A,AB.filter(r => r.company==="A100")).pass,"common region");
assert(compare(AB,AB.map(r => ({...r}))).pass,"correct candidate");
const withoutZero=A.filter(r => r.id!=="L04");
eq(controls(withoutZero).map(g => [g[0],g[3],g[4]]),
  controls(A).map(g => [g[0],g[3],g[4]]),"zero leaves money unchanged");
assert(!compare(A,withoutZero).pass,"missing zero rejected");
const offset=A.map(r => r.id==="L02" ? {...r,net:"225.00"}
  : r.id==="L03" ? {...r,net:"-175.00"} : {...r});
const offsetCheck=compare(A,offset);
assert(!offsetCheck.pass,"offset rejected");
eq(offsetCheck.deltaByCurrency.USD.netSigned,0n,"offset signed");
eq(offsetCheck.deltaByCurrency.USD.netAbs,5000n,"offset absolute");
const outside=A.filter(r => r.id!=="L03").concat(rows.find(r => r.id==="L12"));
eq(controls(outside),controls(A),"wrong scope can preserve all group counts and money");
assert(!compare(A,outside).pass,"wrong scope rejected");
assert(!compare(A,A.concat(A[1])).pass,"duplicate rejected");
assert(!compare(A,A.map(r => r.id==="L02" ? {...r,net:null} : r)).pass,"NULL rejected");
assert(!compare(A,A.map(r => r.id==="L02" ? {...r,currency:"EUR"} : r)).pass,"currency rejected");
const cross=A.map(r => r.id==="L02" ? {...r,net:"190.00"}
  : r.id==="L05" ? {...r,net:"410.00"} : r);
const crossCheck=compare(A,cross);
eq(crossCheck.deltaByCurrency.USD.netSigned,-1000n,"USD delta separate");
eq(crossCheck.deltaByCurrency.EUR.netSigned,1000n,"EUR delta separate");
assert(!crossCheck.pass,"no cross-currency cancellation");
const S2=rows.filter(r => r.id!=="L08").map(r => ({...r,snapshot:"S2",
  ...(r.id==="L02" ? {net:"240.00",cost:"144.00"} : {})}));
// Keep L16 outside the current snapshot contract instead of importing old S0.
S2.find(r => r.id==="L16").snapshot="S0";
S2.push({...rows[6],id:"L17",doc:"D017",snapshot:"S2",net:"120.00",cost:"72.00"});
const A2=scope(S2,"U_A","S2"),AB2=scope(S2,"U_AB","S2");
eq(controls(A2),[["EUR",2,2,35000n,21000n],["USD",4,3,109000n,65400n]],"A S2");
eq(controls(AB2),[["EUR",4,4,55000n,34000n],["USD",7,6,196000n,120100n]],"AB S2");
assert(!compare(AB2,AB).pass,"old snapshot cannot pass S2 contract");
function peakActive(intervals) {
  const events=[];
  for (const [s,e] of intervals) {
    assert(Number.isFinite(s) && Number.isFinite(e) && e>s,"bad interval");
    events.push([s,1],[e,-1]);
  }
  events.sort((a,b) => a[0]-b[0] || a[1]-b[1]);
  let active=0,peak=0;
  for (const [,delta] of events) { active+=delta; peak=Math.max(peak,active); }
  assert(active===0,"intervals close"); return peak;
}
const intervalsC=[[0,800],[0,600],[100,900],[300,1000],[400,700],[600,1100]];
const intervalsD=[[0,800],[0,600],[100,900],[600,1100],[800,1300],[1100,1600]];
eq(peakActive(intervalsC),5,"C concurrent peak");
eq(peakActive(intervalsD),3,"D concurrent peak");
const samples={A:[1.8,2,2.1,1.9,2.2],B:[6.6,6.9,7.2,7,7.4],
  C:[2.6,2.8,2.9,2.7,3.1],D:[2.7,2.9,3,2.8,3.2]};
const profiles={A:{n:120,r:4,cpuMs:160,mib:2,opensPeak:3,active:2},
  B:{n:600,r:6,cpuMs:250,mib:8,opensPeak:20,active:6},
  C:{n:600,r:4,cpuMs:180,mib:3,opensPeak:20,active:5},
  D:{n:360,r:4,cpuMs:180,mib:3,opensPeak:6,active:3}};
const median = a => [...a].sort((x,y) => x-y)[Math.floor(a.length/2)];
function load(p,times) {
  const m={reqHour:p.n*p.r+600,cpuSecHour:p.n*p.r*p.cpuMs/1000+120,
    mibHour:p.n*p.mib+600,peakReqMinute:p.opensPeak*p.r+10,
    active:p.active,median:median(times),max:Math.max(...times)};
  m.pass=m.reqHour<=2400 && m.cpuSecHour<=600 && m.mibHour<=2048
    && m.peakReqMinute<=40 && m.active<=4 && m.median<=3 && m.max<=4;
  return m;
}
const loads=Object.fromEntries(Object.entries(profiles).map(([id,p]) => [id,load(p,samples[id])]));
eq([loads.A.reqHour,loads.B.reqHour,loads.C.reqHour,loads.D.reqHour],
  [1080,4200,3000,2040],"total requests");
eq([loads.A.cpuSecHour,loads.B.cpuSecHour,loads.C.cpuSecHour,loads.D.cpuSecHour],
  [196.8,1020,552,379.2],"source CPU model");
eq([loads.A.mibHour,loads.B.mibHour,loads.C.mibHour,loads.D.mibHour],
  [840,5400,2400,1680],"payload model");
eq([loads.A.pass,loads.B.pass,loads.C.pass,loads.D.pass],[true,false,false,true],"load gates only");
const grow=load({...profiles.D,n:450,opensPeak:8},samples.D);
eq([grow.reqHour,grow.cpuSecHour,grow.mibHour,grow.peakReqMinute],
  [2400,444,1950,42],"hour gate cannot replace minute gate");
assert(!grow.pass,"growth burst rejected");
function ageMinutes(sourceAsOf,observedAt) {
  const source=Date.parse(sourceAsOf),observed=Date.parse(observedAt);
  assert(Number.isFinite(source) && Number.isFinite(observed) && observed>=source,"bad timestamps");
  return (observed-source)/60000;
}
eq(ageMinutes("2026-11-30T09:00:00+07:00","2026-11-30T09:18:00+07:00"),18,"S1 stale");
eq(ageMinutes("2026-11-30T09:10:00+07:00","2026-11-30T09:18:00+07:00"),8,"S2 freshness");
assert((7-median(samples.C))/7===0.6,"median change on given sample");
console.log("LOAD-09 fixture, variants, interval and arithmetic checks PASS; SAP runtime NOT_EXECUTED");
console.log(stable(loads));
```

`compare` không sửa observed, không tự lọc công ty và không suy key từ amount. Các dòng thiếu giá trị được đánh dấu invalid; delta chỉ tính khi hai phía có đúng một dòng và thuộc tính so được. Với khóa thiếu/trùng, kết luận đã không đạt; không cần cộng tiền của các cặp không hợp lệ để tạo một tổng delta có vẻ hoàn chỉnh.

Phép đổi snapshot trong S2 là dữ liệu thay thế giả lập. L16 vốn thuộc S0 được giữ ngoài hợp đồng, không biến thành dòng mới chỉ vì đổi nhãn cả mảng. Khi áp dụng tư duy này vào dự án, mỗi row state phải có nguồn gốc và checkpoint đúng, không lấy thao tác copy dữ liệu học tập làm cách triển khai replication.

## 9. Sản phẩm mẫu: hồ sơ mở rộng LOAD-09

**Kịch bản đầu-cuối.** Đầu vào là hợp đồng LOAD-09/V1, 16 dòng fixture đầu vào, các phương án A–D, tải nền và budget ở mục 5, interval/thời gian ở mục 6 và ca S2 ở mục 7. Người học đi từ expected U_A/U_AB → kiểm vùng A100 không đổi và B200 bổ sung → tính từng cổng tải → đánh giá output tại đúng mốc nguồn → giao hồ sơ quyết định ở mục 9.4. Đầu ra gồm bảng tổng hợp mục 9.3, phiếu đã điền mục 9.4 và các điều kiện nghiệm thu dưới đó; đó là sản phẩm thẩm định **mô hình**, không phải biên bản đã chạy SAP.

### 9.1. Chuẩn bị baseline cùng cửa dừng

Người lập hồ sơ đề xuất một cửa sổ đo phù hợp với đơn vị nguồn, không tự chọn giờ vắng rồi dùng kết luận cho giờ cao điểm. Cần ghi cả công việc khác trùng cửa sổ. Nếu chưa được phép biết chi tiết các job khác, chủ nguồn có thể cung cấp tổng budget/bằng chứng tối thiểu, không cần xuất dữ liệu ngoài quyền của người làm báo cáo.

Trước khi chấp nhận một lượt, kiểm hợp đồng LOAD-09 còn đúng: object/version, snapshot, identity, hành động, phạm vi, đơn vị và trạng thái cache. Gói số đo thiếu request do monitor bị giới hạn không thể được nhận như baseline đầy đủ. Ghi giới hạn coverage và chủ xác nhận thay vì điền 0 ở khoảng trống.

Các cửa dừng được chốt trên giấy gồm vượt phạm vi, sai dữ liệu, metric bắt buộc UNKNOWN, lỗi chưa rõ job còn chạy, hoặc vượt giới hạn đã duyệt. Trong runtime thật, ai dừng bằng cách nào phải thuộc quy trình vận hành của đơn vị; bài không đưa lệnh hủy, script lặp hay cơ chế gây tải.

### 9.2. Tăng một chiều, không nhảy thẳng tới nhu cầu cuối

Một kế hoạch thẩm định hợp lý có các mức đã được duyệt riêng: dữ liệu mẫu đúng, phạm vi U_AB nhỏ, hành vi đọc đại diện, cửa sổ có tải nền, rồi mới xét nhóm người dùng tiếp theo. Mức trước đạt chỉ cho phép trình kết quả để duyệt mức sau, không mặc nhiên là giấy phép tăng tải.

Nếu thêm B200 làm một query phải dùng mapping khác, cần đưa mapping ấy vào contract và oracle. Nếu tăng lượt mở làm cache dùng khác, phải tách số đo theo trạng thái ấy. Nếu thay object nguồn để giảm CPU, phải chứng minh semantic contract và quyền tương đương. Mỗi thay đổi có một chủ quyết định, không trộn tối ưu, đổi quyền và mở audience trong một lượt thiếu dấu vết.

### 9.3. Đọc bảng kết quả tổng hợp của LOAD-09

| Cổng | A: baseline cũ | B: mở rộng đầu | C: sửa hình dạng | D: C + cửa sổ nhỏ hơn |
|---|---|---|---|---|
| Phạm vi U_AB mới | Không đáp ứng yêu cầu mới | Expected U_AB | Expected U_AB | Expected U_AB |
| Dữ liệu fixture đúng | Có bộ chuẩn U_A | Có thể kiểm riêng | Có thể kiểm riêng | Có thể kiểm riêng |
| Request theo giờ | 1080, đạt | 4200, không đạt | 3000, không đạt | 2040, đạt mô hình |
| CPU theo giờ | 196.8, đạt | 1020, không đạt | 552, đạt | 379.2, đạt mô hình |
| Payload theo giờ | 840, đạt | 5400, không đạt | 2400, không đạt | 1680, đạt mô hình |
| Peak request/phút | 22, đạt | 130, không đạt | 90, không đạt | 34, đạt mô hình |
| Active request mẫu | 2, đạt | 6, không đạt | 5, không đạt | 3, đạt mẫu |
| Median/max mẫu | 2/2.2 s | 7/7.4 s, không đạt | 2.8/3.1 s, đạt mẫu | 2.9/3.2 s, đạt mẫu |
| Runtime nguồn và dịch vụ | Chưa thực hiện trong bài | Chưa thực hiện | Chưa thực hiện | Chưa thực hiện |

Bảng không tự điền “PASS sản xuất” cho D. Nó chỉ chỉ ra ứng viên D không bị bác bởi các phép tính đã cho, còn C không thể được nhận chỉ vì đã nhanh hơn. Nhu cầu 600 lượt/giờ vẫn chưa được giải quyết bằng D; nếu doanh nghiệp không chấp nhận 360 lượt/giờ, phải tiếp tục thiết kế hoặc thay hợp đồng bằng quyết định minh bạch.

### 9.4. Hồ sơ kết luận mẫu đã điền

```text
CASE: LOAD-09
DECISION_VERSION: V1
SCOPE: U_A -> U_AB, FY2026/011, POSTED, DOC_NET_LOAD_V1
CORRECTNESS: bộ chuẩn S1 và oracle đã cung cấp; runtime chưa thực hiện
COMMON_REGION: A100 phải giữ L01-L06; USD1050/630, EUR350/210
NEW_REGION: chỉ L07-L11/B200; USD650/415, EUR200/130
BASELINE: A phục vụ phạm vi cũ, không thay kết quả U_AB
REJECT_B: vượt request/CPU/payload/peak/active và thời gian mẫu
REJECT_C_AT_600: median tốt hơn nhưng tổng req3000, MiB2400, peak90, active5
CONDITIONAL_CANDIDATE: D tại360 lượt/h và peak6 lượt/phút
D_MODEL: total req2040/h, CPU379.2 s/h, payload1680 MiB/h, peak34/min
D_SAMPLE: active3; median2.9 s; max3.2 s; chưa là SLA
FRESHNESS: tại09:18, S1 tuổi18 không đạt; S2 tuổi8 là kỳ vọng ca mới
OPEN_REQUIREMENT: chủ nghiệp vụ phải chấp nhận cửa sổ360 thay vì600
OPEN_RUNTIME: source metrics, identity, dữ liệu và freshness trên đường thật
NEXT_DECISION: chủ nguồn/vận hành duyệt kế hoạch nhỏ có giới hạn, không tự chạy
PRODUCTION_APPROVAL: NOT_GRANTED_BY_THIS_LESSON
```

Ba quyết định thiết kế cần giải thích được:

1. **Dữ liệu và quyền là cửa trước hiệu năng.** Hai phạm vi có expected riêng, vùng chung được đối chiếu theo khóa; không mượn tài khoản rộng hoặc bỏ dòng 0 để giảm tải.
2. **Đọc cả cửa sổ và peak.** C giảm công việc mỗi lượt nhưng 600 lượt vẫn tạo tổng request/payload và peak không đạt; một tối ưu đơn lẻ không thay kế hoạch sử dụng.
3. **D chỉ là ứng viên có điều kiện.** Giãn cửa sổ không giải quyết nguyên trạng nhu cầu 600 lượt/giờ; quyết định cần chủ nghiệp vụ và bằng chứng vận hành, không được gọi là đã mở rộng thành công.

Các tiêu chí bàn giao làm cho phiếu có thể bị bác bỏ bằng bằng chứng, thay vì chỉ có kết luận của người viết:

| Given — Dữ kiện | When — Phép kiểm trên mô hình | Then — Kết luận và giới hạn |
|---|---|---|
| Expected U_A và U_AB cùng S1 | So đúng sáu khóa A100 và phần B200 thêm vào | Vùng chung không đổi; chỉ L07–L11 là phần tăng, không nhận C300 dù tổng khớp |
| C tại 600 lượt/giờ | Đọc đủ tổng request, CPU, payload, peak và active | Bác C ở mức này: bốn cổng không đạt dù median và CPU đạt |
| D tại 360 lượt/giờ, peak 6 lượt/phút | Đối chiếu model/sample với từng budget | Chỉ ghi ứng viên có điều kiện; cần chủ nghiệp vụ chấp nhận mức phục vụ nhỏ hơn và chưa có runtime PASS |
| D có tải mô hình đạt nhưng output S1 được xem lúc 09:18 | Tính source age = 18 phút | HOLD cổng độ mới; không dùng giờ job kết thúc hay kết quả mô hình để bỏ qua dữ liệu cũ |
| CPU nguồn bắt buộc hoặc correlation chưa có | Rà tính đầy đủ của gói bằng chứng | UNKNOWN/HOLD phần chưa chứng minh; chỉ trình yêu cầu bằng chứng tối thiểu cho đúng chủ, không mở quyền hoặc chạy thử |

### 9.5. Khi bằng chứng hoặc kết quả không đủ

- Nếu chỉ có report duration mà thiếu CPU nguồn bắt buộc: giữ UNKNOWN ở CPU, không gắn median làm số thay thế.
- Nếu nguồn không cho phép metric chi tiết: ghi phần thông tin tổng hợp được phép và điều kiện chưa thể nhận. Không yêu cầu quyền quản trị rộng cho người xem chỉ để hoàn tất mẫu.
- Nếu output có C300: dừng phân phối và chuyển đầu mối; không khám phá thêm xem còn bao nhiêu công ty khác.
- Nếu D đạt tải nhưng S1 đã 18 phút tuổi: cổng dịch vụ chưa đạt, không đổi timestamp hay hạ ngưỡng để chốt.
- Nếu lịch nhỏ làm hàng đợi người dùng vượt yêu cầu nghiệp vụ: báo rõ tradeoff, không chỉ trình bảng CPU đẹp.

## 10. Ma trận kiểm thử cho hồ sơ mở rộng

Mỗi hàng là một ca độc lập. Các kết quả số là kỳ vọng học tập, không phải log của tenant. Với các ca runtime, giữ trạng thái chưa thực hiện cho đến khi có bằng chứng được phép.

| Mã | Dữ kiện hoặc thay đổi | Kết quả bắt buộc |
|---|---|---|
| LD01 | U_A/S1 đúng | 6 dòng/5 chứng từ; USD: NET 1050, COST 630; EUR: NET 350, COST 210 |
| LD02 | U_AB/S1 đúng | 11 dòng/10 chứng từ; USD: NET 1700, COST 1045; EUR: NET 550, COST 340 |
| LD03 | So phần A100 trong U_AB với U_A | Cùng sáu khóa và amount, không chỉ tổng |
| LD04 | Bỏ L04 bằng 0 | Từ chối độ phủ dù tiền không đổi |
| LD05 | L02 +25 USD, L03 −25 USD | Từ chối ở mức dòng; net delta = 0, absolute delta = 50 USD |
| LD06 | Thay L03 bằng L12 | Từ chối phạm vi dù số dòng, số chứng từ và bộ tiền theo currency khớp |
| LD07 | Append lại L02 hoặc toàn U_A | Bắt khóa trùng, không làm delta theo cặp không hợp lệ |
| LD08 | L02 NULL hoặc chuyển nhầm currency | Từ chối chất lượng/thuộc tính, không bù 0 hoặc trừ chéo tiền |
| LD09 | C tại 600 lượt/h | CPU 552 đạt nhưng request 3000, payload 2400, peak 90 và active 5 không đạt các ngưỡng tương ứng |
| LD10 | D tại 360 lượt/h, peak 6 lượt/phút | Các phép tính tải đạt budget của case; chưa là runtime PASS |
| LD11 | D tăng lên 450 lượt/h, peak 8 lượt/phút | Theo giờ: 2400 request, 444 CPU-s, 1950 MiB đều đạt; peak 42 request/phút không đạt |
| LD12 | Kết thúc/bắt đầu cùng t = 600 ms | Interval C có peak 5, không tạo peak 6 giả |
| LD13 | Có 100 dòng Remote Queries trên màn hình | Chưa có căn cứ toàn cửa sổ chỉ có 100 request |
| LD14 | Chỉ có estimate E4 | Không ghi actual, source scan hoặc CPU là số đo đã có |
| LD15 | S2 xóa L08, sửa L02, thêm L17 | AB vẫn 11 dòng/10 chứng từ nhưng USD có NET 1960, COST 1201; count không chứng minh đúng trạng thái |
| LD16 | Xem lúc 09:18, output thuộc S1 hoặc S2 | Tuổi 18 phút không đạt, tuổi 8 phút đạt cổng độ mới của case |
| LD17 | Thiếu CPU hoặc source identity | Giữ UNKNOWN/blocked cho cổng liên quan, không tự cấp quyền |
| LD18 | Một retry thành công sau lỗi | Giữ lịch sử lỗi và request retry, không chỉ báo lượt cuối |

[SAP: Monitoring System Disk, Memory, and Performance](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/monitoring-system-disk-memory-and-performance-bce718d.md) cung cấp góc nhìn về task, memory và các sự kiện queue/reject trong Datasphere. Trong hồ sơ này, bằng chứng ấy bổ sung cho kiểm tải nguồn, không thay thế. Tải nguồn có thể là điểm chặn dù tenant Datasphere chưa có cảnh báo, và chiều ngược lại cũng cần được xét riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Vì sao kết luận không đứng vững | Cách sửa trong LOAD-09 |
|---|---|---|
| Một user bằng một request | Một hành động có nhiều yêu cầu và retry | Tương quan lượt mở với đúng request; dùng R = 4 hoặc 6 theo phương án |
| C có 2400 request/h nên vừa budget | Bỏ 600 request/h tải nền, đúng số ở sai phạm vi | So tổng 3000 với ngưỡng 2400; ghi thành phần bao hàm |
| CPU 552 đạt nên C đạt | Bỏ payload, peak và đồng thời | Giữ mỗi cổng một kết luận, không lấy trung bình điểm |
| Lấy trung bình giờ thay phút cao điểm | Burst bị pha loãng | Đọc riêng peak của C là 90 và của D là 34 request/phút |
| Cộng duration request thành report time | Các khoảng có thể chồng nhau | Giữ end-to-end riêng; dùng interval cho active |
| Rows của monitor là rows quét nguồn | Hai số không cùng định nghĩa hoặc ranh giới đo | Ghi từ điển metric và bằng chứng nguồn độc lập |
| Sửa estimate thành actual để đủ bảng | Mất phân biệt dự đoán và quan sát | Giữ hai cột E4: B là 10000/40000, C là 8000/10000 |
| Bỏ timeout khỏi mẫu | Trải nghiệm xấu bị xóa | Lưu mẫu số, lỗi và trạng thái chưa có completion |
| L04 bị bỏ nhưng tiền khớp | Số 0 không đóng góp tiền vẫn đóng góp khóa | Kiểm 6 dòng/5 chứng từ, thay vì 5/4, và missing key |
| Đổi U_A thành account rộng để so dễ | Khác danh tính làm mất bằng chứng quyền | Dùng expected riêng và vùng giao nhau được duyệt |
| Cache S1 để giảm tải nhưng ghi mới lúc 09:17 | Giờ thao tác không phải mốc nguồn | Tại 09:18 vẫn có tuổi 18 phút, chưa đạt freshness |
| Tự tạo statistics hoặc bật trace rộng | Thu bằng chứng cũng có tải, quyền và dữ liệu nhạy cảm | Đề nghị đúng chủ đánh giá; không thao tác trong bài |
| Tăng limits để xóa reject | Đổi guardrail chưa chứng minh đủ tài nguyên | Giữ budget, tìm nguyên nhân và trình thay đổi nếu cần |
| Gọi D là lời giải cho 600 lượt/h | D chỉ mô hình 360 lượt/h và peak 6 lượt/phút | Ghi yêu cầu còn mở; cần chủ nghiệp vụ chấp nhận đánh đổi |

Một cách viết tốt không né sự thiếu hụt: “C cải thiện median trên bộ số giả lập nhưng chưa được chấp nhận ở 600 lượt/h do các cổng request, payload, peak và đồng thời. D là ứng viên nhỏ hơn với yêu cầu nghiệp vụ còn chờ quyết định. Chưa có bằng chứng runtime để mở audience thật.” Câu đó hữu ích hơn một phần trăm cải thiện không có phạm vi.

## Bài thực hành

Các bài sau chỉ dùng fixture và số giả lập. Không có yêu cầu chạy lên SAP, gọi connection, tạo user hoặc sinh tải. Các phép thay dòng là ca độc lập, không cộng dồn.

### Bài 1. Tách phần tăng đúng nghiệp vụ

**Đầu vào:** Fixture 16 dòng ở mục 4.1 và lát S1, khóa bảy trường và policy U_A/U_AB của LOAD-09; dùng nguyên amount, không đổi currency.

**Đầu ra:** Tính số dòng/chứng từ và NET/COST của U_A, U_AB. Lập bảng phần B200 bổ sung riêng theo currency. Giải thích vì sao DOCUMENT = D001 ở A100 và B200 không phải một chứng từ duy nhất, và vì sao không được tính tổng tiền chung USD + EUR.

### Bài 2. Hai bản đều nhanh và cùng tổng

**Đầu vào:** Hai observed độc lập cùng bắt đầu từ U_A/S1: bản thứ nhất bỏ L04; bản thứ hai chỉ thay L03 bằng L12. Không áp hai thay đổi lên cùng mảng.

**Đầu ra:** Với mỗi bản, ghi rows, distinct documents, khóa thiếu/thừa và kiểm tra tối thiểu bắt lỗi trước khi so thời gian. Kết luận các cột rows, distinct documents và NET/COST theo currency có đủ loại bản thứ hai không, kèm lý do.

### Bài 3. Đọc đúng các cổng của C và D

**Đầu vào:** Profiles C/D ở mục 5.1–5.2, tải nền 600 request/h, 120 CPU-s/h, 600 MiB/h và peak 10 request/phút; giữ mọi budget của case. Biến thể tăng D chỉ đổi thành 450 lượt/h và peak 8 lượt/phút, các hằng số mỗi lượt không đổi.

**Đầu ra:** Một bảng tổng request, CPU, payload và peak phút cho C, D và biến thể. Giải thích vì sao C không được chấp nhận dù median 2,8 giây và CPU 552 CPU-s/h, rồi chỉ rõ cổng chặn biến thể D.

### Bài 4. Đồng thời không phải số người xem

**Đầu vào:** Sáu interval của C và D ở mục 6.1, quy ước nửa mở [start, end); không thêm request khác vào mẫu.

**Đầu ra:** Tìm peak của mỗi mẫu, nêu các request active tại một mốc đạt peak và giải thích xử lý tại 600 ms. Kết luận có thể dùng peak 3 của mẫu D để khẳng định 360 lượt/h tương lai luôn có tối đa 3 request active không; ghi giới hạn độ phủ cần giữ.

### Bài 5. Bằng chứng thiếu không phải số 0

**Đầu vào:** Ảnh Remote Queries hiển thị 100 statement; median report 2,9 giây; CPU nguồn chưa có; một số task không hiện memory. Không có gói correlation bổ sung.

**Đầu ra:** Viết bốn dòng kết luận riêng cho count, median, CPU nguồn và memory; giữ UNKNOWN đúng chỗ. Liệt kê metadata tối thiểu trong yêu cầu gửi đầu mối nguồn để họ cung cấp bằng chứng tương thích, không xin thêm quyền rộng hay bật tracing.

### Bài 6. Count không đổi, trạng thái đã đổi

**Đầu vào:** Ca độc lập S2 ở mục 7.2: L02 thành NET240/COST144; xóa L08; thêm L17 USD120/COST72; output S1 có mốc 09:00, S2 có mốc 09:10, cùng timezone +07:00; quan sát lúc 09:18 và ngưỡng 10 phút.

**Đầu ra:** Tính USD NET/COST/MARGIN và count của U_AB/S2, tuổi nguồn của từng output, rồi viết kết luận độ mới và điều kiện so correctness cùng mốc. Trả lời có được bỏ L08 khỏi expected S1 để bản cũ trông khớp không, kèm lý do.

### Bài 7. Viết quyết định mà người duyệt dùng được

**Đầu vào:** Giữ hợp đồng yêu cầu mới 600 lượt/h, các kết quả A–D và tình trạng chưa thực hiện SAP runtime trong hồ sơ LOAD-09/V1. Chủ nghiệp vụ chưa xác nhận chấp nhận 360 lượt/h.

**Đầu ra:** Soạn bốn đến sáu câu cho chủ nguồn và chủ nghiệp vụ: loại B/C ở 600 lượt/h vì đâu; D chỉ có thể được xem xét tại mức nào; điều gì chưa được giải quyết; cổng nào còn chờ runtime; điều kiện nào buộc dừng. Không viết “đã mở rộng thành công” hoặc “SLA đạt” khi chưa có bằng chứng đó.

<details>
<summary>Gợi ý lời giải và lập luận Bài 1–7</summary>

**Bài 1.** U_A có 6 dòng/5 chứng từ: USD có NET 1050, COST 630; EUR có NET 350, COST 210. U_AB có 11 dòng/10 chứng từ: USD có NET 1700, COST 1045; EUR có NET 550, COST 340. B200 thêm 5 dòng/5 chứng từ: USD có NET 650, COST 415; EUR có NET 200, COST 130. Khóa chứng từ gồm COMPANY cùng các phạm vi nguồn/client/ledger/FY nên D001 của hai công ty khác nhau. USD và EUR khác đơn vị; hợp đồng không có quy đổi nên không cộng chéo.

**Bài 2.** Bỏ L04 còn 5 dòng/4 chứng từ và thiếu khóa L04, tiền vẫn khớp. Thay L03 bằng L12 có cùng 6 dòng/5 chứng từ và cùng bộ tiền từng currency trong fixture: L03 và L12 đều là một chứng từ USD riêng với NET −150, COST −90. Tuy nhiên, observed thiếu khóa L03 và thừa khóa L12 thuộc C300. Count và amount nhóm không đủ loại bản thứ hai; cần so tập khóa hai chiều, quyền và thuộc tính trước khi coi nhanh hơn là cải thiện.

**Bài 3.** C có tổng 3000 request/h, 552 CPU-s/h, payload 2400 MiB/h, peak 90 request/phút và active 5. C vi phạm request, payload, peak và active dù median đạt. D có các giá trị tương ứng 2040, 379,2, 1680, 34 và active 3, đạt mô hình giới hạn đã cho. D tại 450 lượt/h có 2400 request/h, 444 CPU-s/h, 1950 MiB/h nhưng peak 42 > 40 request/phút nên không được chấp nhận. Bằng ngưỡng request theo giờ không làm peak biến mất.

**Bài 4.** C có peak 5, ví dụ tại t=400 ms là Q1/Q2/Q3/Q4/Q5; D có peak 3, ví dụ tại t=100 ms là Q1/Q2/Q3. Kết thúc Q2 tại 600 ms được xử lý trước bắt đầu Q6 nên không tạo trạng thái 6 active giả trong C. Kết quả chỉ cho interval mẫu, không bảo đảm toàn lịch hoặc workload khác. Phải nêu độ phủ, cách tương quan và điều kiện phân bố; không suy từ throughput theo giờ sang một concurrency chắc chắn.

**Bài 5.** 100 statement là giới hạn nhìn thấy của monitor theo tài liệu, chưa phải tổng count cửa sổ. Median 2,9 giây chỉ là trải nghiệm mẫu. CPU nguồn và các metric thiếu giữ UNKNOWN, không điền 0; cổng bắt buộc chưa đủ bằng chứng. Gửi RUN_ID/object version, cửa sổ có timezone, danh tính và đường truy cập đã duyệt, cùng định nghĩa metric cần; chủ nguồn quyết định gói tổng hợp hoặc ẩn danh thích hợp. Không yêu cầu mật khẩu, quyền quản trị hoặc raw trace không cần thiết.

**Bài 6.** USD NET = 1700 + 40 + 100 + 120 = 1960; COST = 1045 + 24 + 60 + 72 = 1201; MARGIN = 759. U_AB vẫn có 11 dòng/10 chứng từ. S1 có tuổi 18 phút, không đạt ngưỡng 10 phút; S2 có tuổi 8 phút, đạt cổng độ mới. Chỉ so giá trị như hai kết quả cùng checkpoint sau khi căn đúng ngữ cảnh. Không sửa expected S1 để che dữ liệu cũ hoặc làm mất lịch sử; tạo bộ expected S2 và RUN_ID mới khi hợp đồng chuyển mốc.

**Bài 7.** Một phương án: “B không qua các cổng tải và thời gian mẫu; C giảm median từ 7 xuống 2,8 giây nhưng chưa được chấp nhận ở 600 lượt/h do request, payload, peak và active. D tại 360 lượt/h và peak 6 lượt/phút có mô hình 2040 request/h, 379,2 CPU-s/h, 1680 MiB/h, 34 request/phút cùng active 3. Đề nghị chủ nghiệp vụ xác nhận mức phục vụ nhỏ hơn, không coi D đã đáp ứng 600 lượt/h. Danh tính, tính đúng dữ liệu, độ mới và số đo trên đường thực chưa được kiểm chứng nên chưa có chấp thuận mở audience. Nếu có dữ liệu ngoài phạm vi, metric bắt buộc còn UNKNOWN, lỗi chưa rõ hoặc vượt budget đã duyệt thì giữ hồ sơ ngoại lệ và dừng theo quy trình vận hành đã thống nhất.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng thêm một công ty nhưng số request mỗi lượt có thể đổi, chứ không chỉ số dòng kết quả?
2. Khi nào CPU-second lớn hơn elapsed-second không mâu thuẫn, và thiếu gì để suy ra CPU percent?
3. Nếu Remote Queries có Rows = 40000, vì sao chưa được ghi “nguồn quét 40000 dòng”?
4. Vì sao một bản report không có lỗi vẫn có thể không đạt?
5. Đã giảm median 60% có cho phép bỏ cổng payload hoặc peak không?
6. Source timestamp, job end và observedAt trả lời ba câu hỏi gì khác nhau?
7. Tại sao tạo statistics hoặc thu thêm trace cần được đưa vào kế hoạch có phê duyệt, thay vì coi là thao tác không ảnh hưởng?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm</summary>

1. Hình dạng visual, drill, lookup, phân trang hoặc cách tạo truy vấn có thể đổi. Cần tương quan request thực của hành động, không suy tuyến tính chỉ từ số công ty.
2. CPU có thể cộng công việc nhiều thread chồng nhau; elapsed là thời gian đồng hồ. Muốn CPU percent cần đúng năng lực core, ranh giới hệ thống, khoảng đo và định nghĩa metric, không tự giả định.
3. Trường Rows và scan nguồn không được cho cùng định nghĩa. Cần metric nguồn và ranh giới đã xác nhận, không đổi nhãn một con số đang có.
4. Có thể thiếu/thừa khóa, sai quyền, số tiền NULL, dữ liệu cũ hoặc tải vượt budget dù không có error kỹ thuật. Các cổng là độc lập.
5. Không. C cho ví dụ median đạt nhưng tổng request, payload, peak và active chưa đạt; hiệu năng là nhiều điều kiện chứ không một điểm trung bình.
6. SOURCE_AS_OF chỉ mốc nguồn của chính output; job end chỉ khi lượt xử lý kết thúc; observedAt là khi đánh giá bản đang xem. Job end mới không làm source age cũ trở thành mới.
7. Các hoạt động quan sát có thể phát sinh công việc, quyền và dữ liệu nhạy cảm; tài liệu SAP cũng cảnh báo tải khi tạo statistics. Chỉ đề nghị đúng người chịu trách nhiệm và không tự bật hoặc chạy trong bài này.

</details>

Một gói bàn giao tối thiểu gồm hợp đồng LOAD-09/V1, bảng fixture và expected, manifest các RUN_ID, từ điển metric, bảng thành phần tải nền/report, bộ interval/thời gian, quyết định từng cổng và danh sách điều chưa biết. Không cần giữ secret hay bản trace toàn nguồn để chứng minh một phép nhân đơn vị. Nếu dữ kiện không đủ, gói phải nói rõ còn thiếu ai xác nhận gì.

## Checklist nghiệm thu

Trước khi đưa hồ sơ cho người duyệt, tự đối chiếu:

- [ ] Phạm vi cũ/mới và hành động đo đã được tách khỏi hình dạng truy vấn.
- [ ] Mỗi metric có ranh giới, đơn vị, thời điểm và chủ cung cấp.
- [ ] Tải nền không trùng với phần report đang cộng; peak không bị trung bình giờ che.
- [ ] Khóa, amount, currency và danh tính được so trước khi kết luận hiệu năng.
- [ ] U_A/U_AB và S1/S2 có expected riêng; dữ liệu cũ không được đổi nhãn thành mới.
- [ ] L04, sai phạm vi nhưng tổng tiền khớp, delta bù trừ, trùng, NULL và currency có ca thử.
- [ ] D được ghi là ứng viên có điều kiện tại 360 lượt/h, chưa giải quyết nhu cầu 600 lượt/h.
- [ ] Mọi phần chưa có SAP runtime vẫn ghi NOT_EXECUTED hoặc UNKNOWN.
- [ ] Interval dùng [start, end), xử lý end trước start cùng mốc; peak chỉ được kết luận trong phạm vi mẫu quan sát.
- [ ] Estimate/actual chỉ so cùng cạnh plan; Rows của monitor không bị đổi nhãn thành source rows read.
- [ ] Các metric bắt buộc thiếu và lịch sử lỗi/retry được giữ lại; không điền 0, bỏ timeout hay chỉ báo lần cuối.
- [ ] Kế hoạch runtime nếu có phải do đúng chủ nguồn/vận hành duyệt phạm vi, budget, cửa dừng và audience bằng chứng; bài không tự cấp quyền thực hiện.

## Ghi nhớ

Kết luận tốt của bài không phải một nút “mở cho tất cả”, mà là quyết định biết giới hạn: dữ liệu đúng, quyền đúng, bộ số đủ, cổng đạt hoặc không đạt và người chịu trách nhiệm cho bước tiếp. Đó là cách bảo vệ cả chất lượng báo cáo lẫn hệ thống nguồn khi mở rộng sản phẩm dữ liệu SAP.

## Tài liệu tham khảo

Các nguồn sau là tài liệu chính thức SAP, đối chiếu ngày **17/12/2026**. LOAD-09, persona, fixture, budget, benchmark, lịch request và tiêu chí chấp nhận là thiết kế học tập của bài; chúng không phải số đo tenant, giới hạn mặc định, quy trình kế toán chuẩn hoặc chứng nhận hiệu năng từ SAP. Các trang SAP-docs được đọc trực tiếp; khi áp dụng thực tế phải chọn đúng phiên bản, loại space, connection, adapter và đường tiêu thụ.

1. [SAP-docs — Monitoring Remote Queries](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-remote-queries-806d7f0.md): phạm vi federation, giới hạn quan sát, duration/Rows và request liên quan.
2. [SAP-docs — Reviewing Task Logs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/reviewing-task-logs-399e52f.md): duration, CPU, records và điều kiện xuất hiện metric theo hoạt động.
3. [SAP-docs — Creating Statistics for Your Remote Tables](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/creating-statistics-for-your-remote-tables-e4120bb.md): statistics, giới hạn adapter và chi phí có thể phát sinh tại nguồn.
4. [SAP-docs — Set Priorities and Statement Limits for Spaces or Groups](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Creating-Spaces-and-Allocating-Storage/set-priorities-and-statement-limits-for-spaces-or-groups-d66ac1e.md): workload management phía Datasphere, không thay năng lực và budget của nguồn.
5. [SAP-docs — Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md): công việc trung gian, remote filters và phân biệt tài nguyên của đường xử lý.
6. [SAP Learning — Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f): federation, replica và vòng đời cập nhật tương ứng.
7. [SAP-docs — Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): ngữ cảnh bảo vệ mức dòng theo đối tượng và đường dùng.
8. [SAP-docs — Monitoring System Disk, Memory, and Performance](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/monitoring-system-disk-memory-and-performance-bce718d.md): quan sát task/statement/memory và các sự kiện queue/reject ở tenant Datasphere.
