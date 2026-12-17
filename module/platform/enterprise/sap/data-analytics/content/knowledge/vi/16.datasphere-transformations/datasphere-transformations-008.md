# Xác định phạm vi ghi và cách xử lý khi chạy lại

> **Trọng tâm bài học:** Bộ lọc quyết định phần nguồn tạo kết quả, không tự giới hạn mọi tác động ghi hoặc làm sạch ở đích. **Nguyên tắc cốt lõi:** Chỉ nghiệm thu chạy lại khi ảnh trong lát đúng theo cùng snapshot và phần ngoài lát được bảo toàn; tính lặp ổn định không thay thế tính đúng, thứ tự phiên bản hoặc bằng chứng vận hành.

## Mục tiêu học tập

- Phân biệt phạm vi đọc, kết quả, tác động đích và phạm vi được chứng nhận trong một đề xuất ghi.
- Tính số dòng, khóa, bản sao dư và tổng từng currency của append, UPSERT, clear-all và đặc tả thay lát.
- Thiết kế expected độc lập cùng tập bảo vệ ngoài phạm vi, giữ dòng bằng 0 và kiểm payload dù tổng tiền khớp.
- Kiểm chứng replay với snapshot cố định, phân biệt đầu vào S2 mới với việc nhận lại S1.
- Xử lý ảnh rỗng, kế hoạch cũ, writer giao nhau và gián đoạn bằng cổng HOLD/UNKNOWN có điều kiện kiểm lại.
- Viết phiếu bàn giao tách PASS của mô hình trong bộ nhớ khỏi khả năng thực thi và công bố trên SAP thật.

Một luồng biến đổi có thể chỉ đọc chứng từ của một công ty trong một tháng nhưng vẫn tác động tới toàn bộ bảng đích. Lỗi nguy hiểm nằm ở chỗ người thiết kế nhìn bộ lọc trong view rồi suy ra rằng mọi thao tác ghi, làm sạch và chạy lại đều bị giới hạn bởi bộ lọc ấy. Hai phạm vi này phải được chứng minh riêng.

Bài thuộc chương **Biến đổi Datasphere**, module **SAP_DATA_ANALYTICS**. Mục đích là kiểm chứng sản phẩm dữ liệu từ chứng từ SAP: chọn đúng phần được cập nhật, giữ phần không được phép thay đổi và xác định lần chạy lại có đang khôi phục cùng một kết quả hay tạo kết quả của một mốc nguồn mới. Không dạy lại toàn bộ cách dựng transformation flow, không coi số dòng đã ghi là bằng chứng đầy đủ cho số liệu báo cáo.

**Ranh giới thực hành:** Tất cả object, chứng từ, số tiền, mã snapshot, generation và run ID bên dưới đều tổng hợp. Đoạn JavaScript chỉ thao tác bản sao mảng trong bộ nhớ; không gọi mạng, không kết nối SAP, không phát lệnh SQL ghi hoặc xóa, không tạo/sửa flow, không deploy và không công bố dữ liệu. Các khái niệm thay lát, khóa đồng thời và bàn giao phiên bản là hợp đồng thiết kế của lab, không phải tên tùy chọn hay bảo đảm giao dịch sẵn có của SAP.

## 1. Bốn phạm vi phải được đặt cạnh nhau

### 1.1 Phạm vi nguồn, đầu ra, tác động và chứng nhận

Trước khi đề xuất chạy một transformation flow, viết bốn câu khác nhau:

| Phạm vi | Câu hỏi phải trả lời | Ví dụ trong bài |
|---|---|---|
| Phạm vi đọc | Nguồn và lát nguồn nào được đọc ở mốc nào? | Snapshot S1; S4A/client 100/VN10/tháng 11 năm 2026 |
| Phạm vi kết quả | Sau filter, join, tính toán còn những grain và khóa nào? | Một dòng cho một dòng chứng từ, năm khóa của lát |
| Phạm vi tác động đích | Những dòng đích nào có thể bị thêm, đổi hoặc mất bởi chế độ ghi? | Các khóa cũ/mới trong P; ngoài P phải giữ nguyên |
| Phạm vi chứng nhận | Bằng chứng đang cho phép kết luận đúng ở đâu? | Tập lát được đối chiếu với S1 và bốn dòng bảo vệ ngoài lát |

Filter là phép chọn dòng cho đầu ra. Nó không tự mô tả việc xử lý những khóa đang có ở đích nhưng không xuất hiện trong đầu ra mới. Một khóa vắng có thể do nguồn thật sự không còn khóa đó, do filter thay đổi, do join làm mất dòng, do quyền đọc, do dữ liệu lỗi hoặc do lần đọc bị cắt. Không thể gán cùng một ý nghĩa “hãy xóa” cho mọi nguyên nhân.

Đặt `T0` là trạng thái đích trước lần xét, `S1` là snapshot nguồn và `C1` là kết quả biến đổi được đề nghị. Một bộ lọc đúng chỉ giúp chứng minh `C1` thuộc phạm vi được chọn. Muốn nói `T1` đúng, còn phải chứng minh cách kết hợp `T0` với `C1`, bao gồm phần không có mặt trong `C1`.

### 1.2 Grain quyết định khóa, không phải tên flow

Lab dùng grain một dòng chứng từ tại một kỳ nghiệp vụ. Khóa gồm:

`system + client + company + fiscalYear + period + document + item`.

Đây là hợp đồng riêng của fixture, không phải khẳng định mọi bảng hay CDS SAP có cùng khóa. Mã nguồn và số dòng được giữ dạng chuỗi, kể cả `100`, `001` hoặc số 0 đầu. `currency` và `signedMinor` là payload cần đối chiếu, không được đưa thêm currency vào khóa chỉ để che một lần đổi tiền tệ sai.

Một view tổng hợp theo công ty/tháng/currency có grain khác. Không được giữ nguyên khóa dòng chứng từ cho đầu ra tổng hợp, cũng không được bỏ khóa khỏi lớp chi tiết rồi dùng `DISTINCT` để chữa bản sao. Nếu có nhiều nguồn hoặc nhiều phiên bản snapshot trong cùng bảng, hợp đồng khóa còn phải xác định rõ các miền nhận dạng đó.

### 1.3 Phần ngoài lát là một cam kết tích cực

“Không định sửa công ty khác” là ý định. “Đã so sánh bốn khóa ngoài lát trước và sau, payload và dấu vết không đổi” là bằng chứng trong fixture. Ở quy mô thật cần cơ chế kiểm soát phù hợp, được người sở hữu dữ liệu chấp thuận; chỉ kiểm một tổng toàn bảng không đủ vì hai thay đổi ngoài lát có thể bù nhau.

Phần ngoài lát trong bài bao gồm: công ty khác, tháng trước, tháng sau và hệ thống khác nhưng có mã công ty/chứng từ trùng. Nó buộc người học chứng minh phạm vi bằng đầy đủ miền định danh thay vì chỉ bằng `company` hoặc `document`.

## 2. Đọc đúng lựa chọn của SAP trước khi thiết kế replay

### 2.1 Không đánh đồng filter với Delete All Before Loading

Tài liệu **Create or Add a Target Table to a Transformation Flow** nêu rằng `Delete All Before Loading = Yes` xóa toàn bộ nội dung bảng đích trước khi nạp; cấu trúc bảng còn lại. Khi không dùng lựa chọn đó, flow thêm dòng mới và cập nhật dòng hiện có bằng UPSERT khi bảng đích có primary key. [SAP: Target Table](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md)

Vì vậy, không diễn giải một filter tháng 11 thành lời hứa rằng lựa chọn xóa toàn bộ chỉ xóa tháng 11. Cũng không diễn giải UPSERT thành “thay ảnh đầy đủ của tháng 11”: khóa vắng khỏi kết quả mới không tự trở thành một dòng cần loại bỏ trong phép UPSERT thuần túy của mô hình bên dưới. Việc truyền xóa theo delta là bài toán khác, phải xác minh đúng nguồn, kiểu nạp và semantics được hỗ trợ.

Trong bài, bảng đích được coi là local table quan hệ của một **standard space dùng HANA**, nguồn snapshot không bật delta capture. Không áp số liệu hoặc thuật toán lab sang file space, Spark, delta capture table hay cơ chế nội bộ khác. Nếu loại đích khác, phải đánh giá lại khả năng sản phẩm trước, không chọn một nút không tồn tại cho loại bảng đó.

### 2.2 Chạy lại Initial Only và nạp delta không có cùng đầu vào

Tài liệu **Creating a Transformation Flow** phân biệt nạp đầy đủ với `Initial and Delta`; nhánh delta yêu cầu các điều kiện của source/target delta capture và các lần sau chỉ lấy phần thay đổi. Một lần chạy flow là sự kiện có kết thúc, không phải tự nó một dịch vụ đồng bộ liên tục. [SAP: Creating a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md)

Lab dùng ảnh đầy đủ của một lát tại S1, không giả lập delta SAP. Đừng đem danh sách vài thay đổi của delta làm `C1` rồi gọi đó là snapshot đầy đủ để thay lát: các dòng không đổi sẽ bị mất. Ngược lại, không thể lấy việc xuất hiện lại năm dòng của snapshot làm bằng chứng rằng nguồn phát năm giao dịch mới.

### 2.3 Watermark không phải giấy phép làm sạch đích

SAP mô tả watermark dùng theo dõi phần dữ liệu đã chuyển trong nhánh delta. Reset watermark khiến lần nạp `Initial and Delta` tiếp theo chuyển lại toàn bộ dữ liệu; tài liệu cũng cảnh báo reset loại bỏ các bản ghi của Data Remediation. Đây là thay đổi vận hành có tác động riêng, không phải thao tác vô hại để thử xem có hết lỗi không. [SAP: Watermarks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/watermarks-890897f.md)

Không dùng thời gian mới nhất của một dòng đích làm watermark tự tạo, không tự sửa watermark trong bài. Nếu đổi bảng đích hoặc muốn làm lại nền delta, cần kế hoạch phục hồi được phép và bằng chứng nguồn đầy đủ; không suy từ việc “flow vừa Completed” rằng bảng mới đã chứa đủ lịch sử.

### 2.4 Simulation không chứng minh việc xóa đã an toàn

Tài liệu **Explore Transformation Flows** cho biết Simulate Run không lưu thay đổi vào bảng đích và **không tính truncate function**. Vì thế, một simulation ra đúng năm dòng không chứng minh lần chạy có làm mất bốn dòng ngoài lát hay không. [SAP: Explore Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/explore-transformation-flows-7588192.md)

Trong bài này không bấm Simulate Run thật. Oracle dưới đây cố ý đặt các kiểu tác động cạnh nhau trong bộ nhớ để học viên không bỏ qua phần mà simulation sản phẩm không bao phủ. Khả năng phục hồi, tính nguyên tử và khóa đồng thời của tenant thật vẫn chưa được kiểm chứng.

## 3. Hợp đồng của tình huống WRITE_SCOPE_08

### 3.1 Yêu cầu bàn giao

Nhóm báo cáo đã có bảng tổng hợp các dòng chứng từ của nhiều phạm vi. Họ yêu cầu làm lại **chỉ** lát S4A/client 100/VN10/năm 2026/kỳ `2026-11` theo snapshot S1, quy tắc R1. Lát tháng 11 phải là ảnh đầy đủ mới, vì một dòng của ảnh cũ không còn thuộc tập kết quả được nghiệm thu. Bốn dòng ngoài lát phải giữ nguyên đúng trạng thái đích T0, ngay cả khi snapshot nguồn mới có giá trị khác cho công ty khác.

Yêu cầu không cho phép “tiện thể làm mới toàn bảng”. Nó cũng không yêu cầu xóa chứng từ trong hệ thống nguồn. Việc một khóa không còn thuộc ảnh kết quả này chỉ có ý nghĩa ở **bảng sản phẩm dữ liệu của lab**.

| Thành phần hợp đồng | Giá trị |
|---|---|
| Phạm vi lát P | S4A, client 100, VN10, fiscalYear 2026, period 2026-11 |
| Snapshot đầu vào | S1, đầy đủ cho P theo giả định fixture |
| Quy tắc biến đổi | R1, giữ signedMinor, không đổi currency, không join thêm |
| Sản phẩm yêu cầu | Current-state của P cùng các dòng ngoài P không đổi |
| Khóa | Đủ bảy trường ở mục 1.2 |
| Tiền | Số nguyên minor units; VND 0 chữ số thập phân, USD 2 chữ số theo giả định bài |
| Đích trước xét | T0 có 9 dòng/9 khóa |
| Cổng nguồn rỗng | Chỉ chấp nhận ảnh rỗng khi có xác nhận đầy đủ và cho phép ảnh rỗng riêng |
| Đồng thời | Một lần cập nhật lát được xét tuần tự, generation lab đọc trước là 7 |
| Kết luận tối đa | PASS/HOLD cho mô hình trong bộ nhớ; SAP runtime chưa thực hiện |

`generation=7` là số phiên bản tổng hợp của trạng thái đích để minh họa kiểm tra kế hoạch còn hiệu lực. Đây không phải số phiên bản object hay API khóa do SAP cung cấp. Một kiểm tra số ở bộ nhớ không triển khai được cơ chế chống ghi đè thật trong cơ sở dữ liệu.

### 3.2 Đích T0 trước khi làm lại lát

Mọi dòng có `fiscalYear=2026`, `item=001`. Các trường không lặp trong bảng phải được hiểu đúng như bảng, không bỏ khỏi khóa.

| Nhãn | system | client | company | period | document | currency | signedMinor | Thuộc P? |
|---|---|---|---|---|---|---|---:|---|
| A | S4A | 100 | VN10 | 2026-11 | D100 | VND | 1200000 | Có |
| B | S4A | 100 | VN10 | 2026-11 | D101 | VND | -200000 | Có |
| C | S4A | 100 | VN10 | 2026-11 | D102 | USD | 10000 | Có |
| D | S4A | 100 | VN10 | 2026-11 | D103 | VND | 0 | Có |
| E | S4A | 100 | VN10 | 2026-11 | D104 | VND | 300000 | Có |
| O1 | S4A | 100 | VN20 | 2026-11 | D200 | VND | 700000 | Không: công ty |
| O2 | S4A | 100 | VN10 | 2026-10 | D100 | VND | 400000 | Không: kỳ |
| O3 | S4A | 100 | VN10 | 2026-12 | D102 | USD | 5000 | Không: kỳ |
| O4 | S4B | 100 | VN10 | 2026-11 | D100 | VND | 600000 | Không: hệ thống |

Tổng T0 tách currency: VND `3000000`, USD `15000` minor. Riêng P: năm khóa, VND `1300000`, USD `10000`. Ngoài P: bốn khóa, VND `1700000`, USD `5000`.

D100 xuất hiện ở ba miền khóa khác nhau A/O2/O4. D102 cũng xuất hiện ở hai kỳ C/O3. Chúng là các dòng hợp lệ khác nhau, không phải bản sao để khử trùng theo document.

### 3.3 Snapshot nguồn S1 và kết quả C1

Trong P, nguồn S1 có A, B, C, D, F dưới đây. E không còn trong ảnh kết quả P được cung cấp. Đối với lab, tính đầy đủ của ảnh S1 là dữ kiện cho trước, không phải kết luận rút từ năm dòng.

| Nhãn | document | currency | signedMinor tại S1 | So với P của T0 |
|---|---|---|---:|---|
| A | D100 | VND | 1100000 | Giảm 100000 |
| B | D101 | VND | -200000 | Không đổi |
| C | D102 | USD | 12500 | Tăng 2500 minor |
| D | D103 | VND | 0 | Không đổi, vẫn phải hiện diện |
| F | D105 | VND | 150000 | Thêm khóa mới |

Tất cả năm dòng giữ các chiều của P, `item=001`. Nguồn còn có O1=750000 VND, O2=400000 VND, O3=5000 USD và O4=600000 VND. Chúng không thuộc phạm vi cập nhật; sau filter, `C1` chỉ gồm A/B/C/D/F. O1 ở đích vẫn phải là **700000**, không được tự cập nhật lên 750000 trong nhiệm vụ này.

Tổng C1: VND `1100000 - 200000 + 0 + 150000 = 1050000`; USD `12500`. Không cộng VND và USD thành một tổng chung.

Tập đích mong đợi T1 được nhập độc lập: A/B/C/D/F theo S1 cộng O1/O2/O3/O4 theo T0. T1 có chín khóa, tổng VND `2750000`, USD `17500`. Bridge VND toàn đích là `3000000 - 100000 - 300000 + 150000 = 2750000`; USD là `15000 + 2500 = 17500`.

## 4. Bốn phép ghi khác nhau trên cùng một C1

Sơ đồ là trình tự đánh giá thiết kế, không phát lệnh ghi lên SAP. C1 đúng chưa đủ cho phép công bố; mọi phương án còn phải được kiểm tác động toàn đích.

```mermaid
flowchart TD
    A["Chốt P snapshot rule và grain"] --> B["Đối chiếu C1 với ảnh nguồn đầy đủ"]
    B --> C{"Candidate hợp lệ và đủ bằng chứng?"}
    C -- Chưa --> H["HOLD hoặc UNKNOWN giữ bản đã chứng nhận"]
    C -- Có --> D["Đánh giá target settings và toàn bộ writer"]
    D --> E{"Tác động trong quyền sở hữu đã duyệt?"}
    E -- Không --> R["Bác bỏ đề xuất hoặc xem lại ranh giới đích"]
    R --> H
    E -- Có --> F["Kiểm mô hình với T0 và expected T1 độc lập"]
    F --> G["So khóa payload tổng currency và phần ngoài P"]
    G --> I{"Đạt dữ liệu và replay cùng S1?"}
    I -- Không --> H
    I -- Có --> J["Ghi PASS riêng mô hình và các giới hạn"]
    J --> K{"Runtime phục hồi và công bố có bằng chứng?"}
    K -- Chưa --> H
    K -- Có --> L["Trình đúng chủ thể quyết định trong phạm vi được phép"]
```

### 4.1 Nối thêm: nhận lại dữ liệu không phải phát sinh mới

Nếu mỗi lần cứ nối C1 vào T0, các khóa A/B/C/D xuất hiện thêm một bản. F là khóa mới, E cũ vẫn còn. Sau lần đầu có 14 dòng vật lý nhưng chỉ 10 khóa phân biệt; có 4 bản sao dư. Tổng VND tăng thành `4050000`, USD thành `27500`.

Lần nối C1 thứ hai tạo 19 dòng, 10 khóa, 9 bản sao dư; VND `5100000`, USD `40000`. Một số báo cáo có thể nhóm theo khóa rồi vô tình chọn một payload, nhưng việc đó không khôi phục được bằng chứng đúng và không được coi là cách làm sạch.

### 4.2 UPSERT theo khóa đầy đủ: replay có thể ổn nhưng ảnh vẫn sai

Mô hình UPSERT thay A/C theo khóa, giữ B/D, thêm F và không tự xóa E vắng khỏi C1. Ngoài P vẫn giữ nguyên. Kết quả có 10 khóa, VND `3050000`, USD `17500`; chỉ một tổng USD đúng không đủ nghiệm thu.

Nhận lại C1 lần hai không làm đổi business state của mô hình UPSERT này. Tuy nhiên, mô hình vẫn không đạt hợp đồng **ảnh đầy đủ của P**, vì E còn ở đích. Đây là ví dụ quan trọng: **có tính chạy lặp không đồng nghĩa có tính đúng theo yêu cầu sản phẩm**.

Nếu hợp đồng được thay thành tích lũy các khóa từng có, việc giữ E có thể là chủ ý. Nhưng đó là một sản phẩm khác, phải được chủ dữ liệu xác nhận; không đổi hợp đồng sau khi thấy cách nạp hiện tại thuận tiện hơn.

### 4.3 Xóa toàn bảng rồi nạp C1: kết quả lát đúng, phần bảo vệ mất

Trong mô hình clear-all, đích sau phép ghi chỉ còn năm dòng C1, khác expected T1. Các tổng của lát đều khớp, nhưng O1/O2/O3/O4 mất hết. Việc chỉ mở filter tháng 11 để kiểm readback có thể che đúng lỗi này.

Người nghiệm thu phải kiểm cả hai điều kiện: P bằng ảnh mới và ngoài P bằng ảnh cũ. Chứng minh điều kiện thứ nhất không suy ra điều kiện thứ hai. Tùy chọn xóa toàn bộ chỉ phù hợp khi hợp đồng thực sự sở hữu toàn bộ nội dung đích và mọi dữ liệu cần giữ đều được dựng lại, với phương án đã được phép; bài này không đáp ứng tiền điều kiện đó.

### 4.4 Thay đúng lát trong mô hình: đặc tả đúng, không phải nút SAP giả định

Hợp đồng mong đợi của lab có thể viết:

`T1 = keep(T0, ngoài P) ∪ C1`.

Các tập phải được kiểm khóa duy nhất, C1 phải nằm hoàn toàn trong P và phản ánh ảnh đầy đủ được phê duyệt. E trong P cũ không còn; O1 ngoài P vẫn giữ 700000. Nhận lại chính C1 trên T1 cho cùng business state T1.

Công thức mô tả **kết quả cần có**, không chỉ định cách hiện thực trên tenant. Không giả định `Delete All Before Loading` là “delete theo P”. Không chèn câu SQL xóa vào SQL view transform. Nếu nền tảng/quyền/kiến trúc không có cách thay lát an toàn đã được xác minh, giữ HOLD và xem lại thiết kế đích, chẳng hạn một đích riêng có ranh giới sở hữu phù hợp hoặc quy trình công bố snapshot được quản trị. Hai hướng này cũng cần đánh giá khả dụng và phê duyệt, không phải lời hứa đã có giao dịch thay lát nguyên tử.

| Ca độc lập | Dòng vật lý | Khóa phân biệt | Bản sao dư | VND minor toàn đích | USD minor toàn đích | Kết luận so với T1 |
|---|---:|---:|---:|---:|---:|---|
| T0 | 9 | 9 | 0 | 3000000 | 15000 | Chưa làm mới P |
| Append một lần | 14 | 10 | 4 | 4050000 | 27500 | HOLD: lặp và E cũ |
| Append hai lần | 19 | 10 | 9 | 5100000 | 40000 | HOLD: replay nhân tác động |
| UPSERT một hoặc hai lần | 10 | 10 | 0 | 3050000 | 17500 | HOLD: E còn |
| Clear-all rồi nạp C1 | 5 | 5 | 0 | 1050000 | 12500 | HOLD: mất 4 khóa ngoài P |
| Thay lát đúng hợp đồng lab | 9 | 9 | 0 | 2750000 | 17500 | PASS business state của fixture |

## 5. Chạy lại điều gì và ở mốc nào?

### 5.1 Định nghĩa khả năng chạy lặp có phạm vi

Gọi `F` là phép áp trạng thái của lab, `P` là lát, `C1` là kết quả cố định tại S1. Mục tiêu replay là:

`business(F(F(T0, C1, P), C1, P)) = business(F(T0, C1, P))`.

Cần cố định snapshot nguồn, quy tắc R1, mapping/khóa, tham số, grain, phạm vi và chính sách khóa vắng. Các lần chạy được xét tuần tự. Một phép tính đọc “nguồn hiện tại”, gọi thời gian hiện tại trong payload nghiệp vụ, lấy bản ghi bất kỳ khi trùng khóa hoặc nhận một bộ tham số khác không có cùng tiền điều kiện.

Không yêu cầu mọi byte của nhật ký hai lần giống nhau. Run R101 và R102 là hai lần thực hiện khác nhau; có thể có hai dòng nhật ký. Điều cần chứng minh là không phát sinh hai giao dịch nghiệp vụ từ một dòng đã nhận lại. Nếu run ID được đưa vào primary key của bảng current-state mà không có lý do đổi grain, mỗi lần chạy có thể thành một phiên bản mới thay vì cập nhật cùng dòng.

### 5.2 S2 không phải replay S1

Trong ca độc lập S2, A đổi thành `1000000` VND và F đổi thành `175000` VND; B/C/D giữ nguyên. Lát có VND `975000`, USD `12500`. Nếu ngoài P vẫn như T0, toàn đích có VND `2675000`, USD `17500`.

Khác biệt VND `-75000` so với T1 là thay đổi đầu vào hợp lệ, không tự nó chứng minh không idempotent. Ngược lại, chạy lại tác vụ cũ với nhãn S1 nhưng vô tình lấy nguồn S2 là lỗi bằng chứng dù kết quả số có vẻ hợp lý. Giữ mã snapshot, dấu vết quy tắc và tham số đã chuẩn hóa trong hồ sơ.

### 5.3 Rỗng có ba nghĩa rất khác

| Tình huống | Được kết luận gì? | Quyết định |
|---|---|---|
| Ảnh P được chủ dữ liệu xác nhận đầy đủ và thực sự rỗng | P mong đợi không còn dòng; ngoài P vẫn phải giữ | Chỉ xét thay lát rỗng khi hợp đồng cho phép và có bằng chứng riêng |
| Đọc trả 0 do filter nhầm VN01 hoặc tháng sai | Không có ảnh hợp lệ của P | HOLD, sửa bằng chứng đầu vào; không dùng 0 như lệnh xóa |
| Query lỗi/timeout/quyền thiếu, công cụ trả mảng rỗng thay lỗi | Chưa biết nguồn có bao nhiêu dòng | UNKNOWN/HOLD, không ghi đè trạng thái đã chứng nhận |

Một ngưỡng “không cho phép giảm quá 20%” có thể là cảnh báo hữu ích nhưng không thay bằng chứng. Có lần giảm hợp lệ 100%, cũng có lỗi chỉ mất dòng D bằng 0 mà tổng tiền không đổi. Lab dùng cổng xác nhận ảnh rỗng, không coi ngưỡng phần trăm là quy tắc SAP mặc định.

### 5.4 Sai thời điểm có thể đảo ngược kết quả đúng

Giả sử kế hoạch S1 đọc generation 7; sau đó S2 đã được một lần cập nhật hợp lệ công bố thành generation 8. Kế hoạch S1 cũ không được tự áp vào trạng thái mới chỉ vì vẫn còn nút Run. Nếu áp S1 sau S2, A/F bị quay về giá trị cũ, dù mỗi phép thay lát riêng rẽ là idempotent đối với snapshot của nó.

Cổng lab từ chối khi generation quan sát không bằng generation kế hoạch mong đợi. Trong thực tế, phải có cách phối hợp/khóa/kiểm phiên bản được nền tảng và tổ chức cho phép, đủ bao trùm các writer có thể đụng cùng đích. Không suy từ việc một flow không chạy song song với chính nó thành việc hai flow khác nhau hoặc một đường ghi khác không thể xung đột.

## 6. Oracle chỉ trong bộ nhớ

Đọc bảng mục 3 và tự dự đoán kết quả trước khi chạy. Mã nhập T0, S1 và expected T1 riêng để việc so sánh không đơn thuần so kết quả với chính nó. Các tên hàm `clearAllModel`, `replaceSliceModel` chỉ thao tác mảng mới; không có lệnh xóa thực tế.

```javascript
// WRITE_SCOPE_08: dữ liệu tổng hợp; chỉ mảng/Map, không mạng hay cơ sở dữ liệu.
const assert = (ok, code) => { if (!ok) throw new Error(code); };
const copy = rows => rows.map(r => ({...r}));
const tuple = (id, system, client, company, period, document, currency, minor, cut) =>
  ({id, system, client, company, fiscalYear:'2026', period, document,
    item:'001', currency, minor, cut});
const T0 = [
  tuple('A','S4A','100','VN10','2026-11','D100','VND',1200000,'S0'),
  tuple('B','S4A','100','VN10','2026-11','D101','VND',-200000,'S0'),
  tuple('C','S4A','100','VN10','2026-11','D102','USD',10000,'S0'),
  tuple('D','S4A','100','VN10','2026-11','D103','VND',0,'S0'),
  tuple('E','S4A','100','VN10','2026-11','D104','VND',300000,'S0'),
  tuple('O1','S4A','100','VN20','2026-11','D200','VND',700000,'S0'),
  tuple('O2','S4A','100','VN10','2026-10','D100','VND',400000,'S0'),
  tuple('O3','S4A','100','VN10','2026-12','D102','USD',5000,'S0'),
  tuple('O4','S4B','100','VN10','2026-11','D100','VND',600000,'S0')
];
const S1 = [
  tuple('A','S4A','100','VN10','2026-11','D100','VND',1100000,'S1'),
  tuple('B','S4A','100','VN10','2026-11','D101','VND',-200000,'S1'),
  tuple('C','S4A','100','VN10','2026-11','D102','USD',12500,'S1'),
  tuple('D','S4A','100','VN10','2026-11','D103','VND',0,'S1'),
  tuple('F','S4A','100','VN10','2026-11','D105','VND',150000,'S1'),
  tuple('O1','S4A','100','VN20','2026-11','D200','VND',750000,'S1'),
  tuple('O2','S4A','100','VN10','2026-10','D100','VND',400000,'S1'),
  tuple('O3','S4A','100','VN10','2026-12','D102','USD',5000,'S1'),
  tuple('O4','S4B','100','VN10','2026-11','D100','VND',600000,'S1')
];
const expectedT1 = [
  tuple('A','S4A','100','VN10','2026-11','D100','VND',1100000,'S1'),
  tuple('B','S4A','100','VN10','2026-11','D101','VND',-200000,'S1'),
  tuple('C','S4A','100','VN10','2026-11','D102','USD',12500,'S1'),
  tuple('D','S4A','100','VN10','2026-11','D103','VND',0,'S1'),
  tuple('F','S4A','100','VN10','2026-11','D105','VND',150000,'S1'),
  tuple('O1','S4A','100','VN20','2026-11','D200','VND',700000,'S0'),
  tuple('O2','S4A','100','VN10','2026-10','D100','VND',400000,'S0'),
  tuple('O3','S4A','100','VN10','2026-12','D102','USD',5000,'S0'),
  tuple('O4','S4B','100','VN10','2026-11','D100','VND',600000,'S0')
];
const fields = ['system','client','company','fiscalYear','period','document','item'];
const key = r => JSON.stringify(fields.map(f => r[f]));
const inP = r => r.system==='S4A' && r.client==='100' && r.company==='VN10'
  && r.fiscalYear==='2026' && r.period==='2026-11';
const valid = rows => {
  for (const r of rows) {
    assert(fields.every(f => typeof r[f]==='string' && r[f].length>0),'KEY_INVALID');
    assert(['VND','USD'].includes(r.currency),'CURRENCY_INVALID');
    assert(Number.isSafeInteger(r.minor),'AMOUNT_INVALID');
  }
};
const unique = rows => {
  valid(rows);
  assert(new Set(rows.map(key)).size===rows.length,'DUPLICATE_KEY');
};
const business = rows => JSON.stringify(rows.map(r =>
  [key(r),r.currency,r.minor]).sort((a,b)=>a[0].localeCompare(b[0])));
const fullState = rows => JSON.stringify(rows.map(r =>
  [key(r),r.currency,r.minor,r.cut]).sort((a,b)=>a[0].localeCompare(b[0])));
const totals = rows => {
  valid(rows);
  const out={VND:0,USD:0};
  for (const r of rows) {
    out[r.currency]+=r.minor;
    assert(Number.isSafeInteger(out[r.currency]),'SUM_UNSAFE');
  }
  return out;
};
const stats = rows => ({rows:rows.length,keys:new Set(rows.map(key)).size,
  copies:rows.length-new Set(rows.map(key)).size,...totals(rows)});
const compare = (expected,actual) => {
  unique(expected); valid(actual);
  const e = new Map(expected.map(r=>[key(r),r]));
  const groups = new Map();
  for (const r of actual) {
    const k=key(r); if (!groups.has(k)) groups.set(k,[]); groups.get(k).push(r);
  }
  const missing=[...e.keys()].filter(k=>!groups.has(k));
  const extra=[...groups.keys()].filter(k=>!e.has(k));
  const duplicateCopies=[...groups.values()].reduce((n,g)=>n+g.length-1,0);
  const changed=[...e.keys()].filter(k=>groups.has(k) && groups.get(k).some(r=>
    r.currency!==e.get(k).currency || r.minor!==e.get(k).minor));
  return {missing:missing.length,extra:extra.length,duplicateCopies,
    changed:changed.length,pass:missing.length===0 && extra.length===0
      && duplicateCopies===0 && changed.length===0};
};
const appendModel=(target,candidate)=>[...copy(target),...copy(candidate)];
const upsertModel=(target,candidate)=>{
  unique(target); unique(candidate);
  const m=new Map(copy(target).map(r=>[key(r),r]));
  for(const r of copy(candidate))m.set(key(r),r);
  return [...m.values()];
};
const clearAllModel=(target,candidate)=>{
  unique(target); unique(candidate); return copy(candidate);
};
const contract={scope:'S4A/100/VN10/2026/2026-11',snapshot:'S1',rule:'R1',
  complete:true,allowEmpty:false,expectedGeneration:7};
const replaceSliceModel=(target,candidate,m,generation)=>{
  unique(target); unique(candidate);
  assert(m.scope===contract.scope && m.rule==='R1','CONTRACT_MISMATCH');
  assert(m.complete===true,'INCOMPLETE_SNAPSHOT');
  assert(typeof m.snapshot==='string' && m.snapshot.length>0,'SNAPSHOT_MISSING');
  assert(candidate.every(r=>inP(r) && r.cut===m.snapshot),'OUTSIDE_SCOPE_OR_CUT');
  assert(candidate.length>0 || m.allowEmpty===true,'EMPTY_UNCONFIRMED');
  assert(generation===m.expectedGeneration,'STALE_PLAN');
  return [...copy(target.filter(r=>!inP(r))),...copy(candidate)];
};
const mustThrow=(fn,code)=>{
  let seen=false;
  try {fn();} catch(e) {seen=e.message===code;}
  assert(seen,'EXPECTED_'+code);
};
const sameStats=(rows,wanted,code)=>assert(
  JSON.stringify(stats(rows))===JSON.stringify(wanted),code);
unique(T0); unique(S1); unique(expectedT1);
const frozenT0=fullState(T0), C1=S1.filter(inP);
sameStats(T0,{rows:9,keys:9,copies:0,VND:3000000,USD:15000},'T0_TOTALS');
sameStats(C1,{rows:5,keys:5,copies:0,VND:1050000,USD:12500},'C1_TOTALS');
const app1=appendModel(T0,C1), app2=appendModel(app1,C1);
const ups1=upsertModel(T0,C1), ups2=upsertModel(ups1,C1);
const clr=clearAllModel(T0,C1);
const right=replaceSliceModel(T0,C1,contract,7);
const replay=replaceSliceModel(right,C1,{...contract,expectedGeneration:8},8);
sameStats(app1,{rows:14,keys:10,copies:4,VND:4050000,USD:27500},'APPEND1');
sameStats(app2,{rows:19,keys:10,copies:9,VND:5100000,USD:40000},'APPEND2');
sameStats(ups1,{rows:10,keys:10,copies:0,VND:3050000,USD:17500},'UPSERT');
sameStats(clr,{rows:5,keys:5,copies:0,VND:1050000,USD:12500},'CLEAR_ALL');
sameStats(right,{rows:9,keys:9,copies:0,VND:2750000,USD:17500},'RIGHT');
assert(business(ups1)===business(ups2),'UPSERT_BUSINESS_IDEMPOTENT');
assert(!compare(expectedT1,ups2).pass,'IDEMPOTENT_BUT_WRONG');
assert(compare(expectedT1,ups1).extra===1,'UPSERT_STALE_E');
assert(compare(expectedT1,clr).missing===4,'CLEAR_LOST_OUTSIDE');
assert(compare(expectedT1,right).pass,'EXPECTED_T1');
assert(fullState(right.filter(r=>!inP(r)))===fullState(T0.filter(r=>!inP(r))),
  'OUTSIDE_CHANGED');
assert(business(replay)===business(right),'SLICE_REPLAY');
assert(fullState(T0)===frozenT0,'T0_WAS_MUTATED');
// Đủ count/tổng vẫn có thể sai: đổi hai payload bù nhau.
const offsetting=copy(right).map(r=>r.id==='A'?{...r,minor:r.minor+100}:
  r.id==='F'?{...r,minor:r.minor-100}:r);
assert(JSON.stringify(totals(offsetting))===JSON.stringify(totals(right)),
  'OFFSET_TOTALS');
assert(compare(expectedT1,offsetting).changed===2,'OFFSET_NOT_DETECTED');
// Mất dòng 0: tổng không đổi, khóa phải bắt lỗi.
const missingZero=right.filter(r=>r.id!=='D');
assert(JSON.stringify(totals(missingZero))===JSON.stringify(totals(right)),
  'ZERO_TOTALS');
assert(compare(expectedT1,missingZero).missing===1,'ZERO_NOT_DETECTED');
// Cổng trước khi thay lát; mọi ca độc lập trên T0.
mustThrow(()=>replaceSliceModel(T0,[...C1,{...C1[0]}],contract,7),'DUPLICATE_KEY');
mustThrow(()=>replaceSliceModel(T0,[...C1,S1.find(r=>r.id==='O1')],contract,7),
  'OUTSIDE_SCOPE_OR_CUT');
mustThrow(()=>replaceSliceModel(T0,C1,{...contract,complete:false},7),
  'INCOMPLETE_SNAPSHOT');
mustThrow(()=>replaceSliceModel(T0,[],contract,7),'EMPTY_UNCONFIRMED');
mustThrow(()=>replaceSliceModel(T0,C1,contract,8),'STALE_PLAN');
mustThrow(()=>replaceSliceModel(T0,C1.map(r=>r.id==='A'?{...r,minor:null}:r),
  contract,7),'AMOUNT_INVALID');
mustThrow(()=>replaceSliceModel(T0,C1.map(r=>r.id==='A'?{...r,currency:null}:r),
  contract,7),'CURRENCY_INVALID');
mustThrow(()=>replaceSliceModel(T0,C1,{...contract,scope:'VN10_ONLY'},7),
  'CONTRACT_MISMATCH');
// Khóa rút gọn sai không duy nhất ngay trên T0: phát hiện trước khi chọn bản thắng.
const weakKey=r=>JSON.stringify([r.company,r.fiscalYear,r.document,r.item]);
assert(new Set(T0.map(weakKey)).size<T0.length,'WEAK_KEY_COLLISION');
// Ảnh rỗng chỉ là ca được xác nhận riêng, không suy từ timeout thành [] có nghĩa.
const empty=replaceSliceModel(T0,[],{...contract,allowEmpty:true,snapshot:'S_EMPTY'},7);
sameStats(empty,{rows:4,keys:4,copies:0,VND:1700000,USD:5000},'EMPTY_CONFIRMED');
assert(fullState(empty)===fullState(T0.filter(r=>!inP(r))),'EMPTY_OUTSIDE');
// S2 là dữ liệu mới, không phải replay S1.
const C2=copy(C1).map(r=>({...r,cut:'S2',minor:r.id==='A'?1000000:
  r.id==='F'?175000:r.minor}));
const next=replaceSliceModel(right,C2,{...contract,snapshot:'S2',expectedGeneration:8},8);
sameStats(next,{rows:9,keys:9,copies:0,VND:2675000,USD:17500},'S2');
assert(business(next)!==business(right),'S2_MUST_DIFFER');
// Audit mỗi run có thể khác mà business state không nhân đôi.
const observedAudit=[{run:'R101',snapshot:'S1'},{run:'R102',snapshot:'S1'}];
assert(observedAudit.length===2 && business(replay)===business(right),'AUDIT_VS_STATE');
const cases={T0,APPEND1:app1,APPEND2:app2,UPSERT:ups1,CLEAR_ALL:clr,
  SLICE:right,REPLAY:replay,EMPTY:empty,S2:next};
for(const [name,rows] of Object.entries(cases))console.log(name,JSON.stringify(stats(rows)));
console.log('ALL_SYNTHETIC_SCOPE_ASSERTIONS_PASSED');
```

### 6.1 Đọc đúng điều oracle chứng minh

Các assertion kiểm tra đúng những giả định đã khai báo: khóa hợp lệ, phạm vi P, ảnh S1 có năm dòng, công thức ghép mảng và expected T1. `complete:true` không đọc SAP để tự chứng minh nguồn đầy đủ. `allowEmpty:true` không là bằng chứng nguồn rỗng. Chúng là các tiền điều kiện mà lab yêu cầu phải có xác nhận bên ngoài trong quy trình thật.

`replaceSliceModel` trả một mảng mới trong một lần gọi đồng bộ. Nó không mô phỏng một người đọc đang thấy trạng thái trung gian giữa xóa và nạp, không có lỗi commit, không có phân vùng/batch, không có retention, quyền hoặc mất kết nối. Tính nguyên tử của hàm JavaScript không phải bằng chứng về tính nguyên tử của một phương án ghi thực tế.

Một candidate thiếu D nhưng vẫn hợp lệ về cấu trúc có thể qua một số cổng kỹ thuật của hàm. Chính việc so với oracle độc lập mới bắt được thiếu khóa D. Đừng thu gọn nghiệm thu thành việc “hàm không ném lỗi”. Cổng semantic/readback là bắt buộc ngoài cổng cấu trúc.

### 6.2 Biên nhận mong đợi

Đầu ra có các nhãn T0, APPEND1, APPEND2, UPSERT, CLEAR_ALL, SLICE, REPLAY, EMPTY, S2 và dòng cuối `ALL_SYNTHETIC_SCOPE_ASSERTIONS_PASSED`. Các tổng của sáu ca đầu khớp bảng mục 4. REPLAY bằng SLICE về business state, EMPTY có bốn khóa ngoài lát, S2 có chín khóa với VND `2675000`/USD `17500`.

Nếu một assertion sai, dừng việc dùng kết quả để giải bài. Kiểm tra lại dữ liệu chép, đơn vị minor, khóa, thứ tự ca và điều kiện snapshot. Không sửa expected cho khớp kết quả vừa tính nếu chưa xác minh nguyên nhân độc lập từ bảng dữ kiện.

## 7. Thiết kế bằng chứng trước, trong và sau một lần ghi được phép

### 7.1 Hồ sơ trước hành động

Một hồ sơ đề xuất đủ dùng cần có:

1. Tên đích, chủ sở hữu, loại space/runtime/storage và toàn bộ writer có thể tác động cùng đích.
2. Phiên bản thiết kế, bản runtime có hiệu lực, target mapping/primary key và setting ghi tương ứng.
3. Phạm vi P đã chuẩn hóa và danh sách chiều không được phép bỏ: system/client/company/năm/kỳ.
4. Snapshot/cut nguồn, quy tắc R1 và bằng chứng đầy đủ của ảnh; các dòng lỗi hoặc bị loại được giải trình.
5. Expected của P, tập bảo vệ ngoài P và các tổng kiểm soát tách currency.
6. Trạng thái đích trước thay đổi và điều kiện từ chối kế hoạch cũ, gồm writer khác và phạm vi giao nhau.
7. Hành vi khi candidate rỗng, lỗi một phần, mất quyền đọc, target không còn khớp baseline hoặc cần chạy lại.
8. Cách tránh công bố trạng thái nửa chừng, cách giữ bản đã chứng nhận và người quyết định phục hồi.

Danh sách là yêu cầu thiết kế; không phải bằng chứng đã có các năng lực đó trên tenant. Nếu thiếu cơ chế bảo vệ một mục bắt buộc, không điền “không áp dụng” cho tiện, không xin quyền rộng hơn chỉ để thử thao tác phá hủy. Ghi HOLD và nêu đúng mục thiếu cho chủ hệ thống.

Theo tài liệu SAP, Save và Deploy có vai trò design-time/runtime khác nhau. Một ảnh editor đang mở không chứng minh setting nào đã được lần chạy sử dụng; hồ sơ phải nối đúng phiên bản runtime. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

### 7.2 Nếu lần chạy bị gián đoạn

Không tự suy “flow Failed thì đích chắc chắn không đổi”, cũng không suy “đã ghi 5 dòng thì đủ T1”. Đầu tiên xác định trạng thái thật đã quan sát được ở đích và bằng chứng của run, sau đó mới đánh giá cách phục hồi được phép. Nếu chưa có readback hoặc không nối được với run tương ứng, kết luận UNKNOWN/HOLD.

Trong lab có thể dựng một trạng thái dở để tính thử, nhưng không dùng nó để đoán transaction boundary của SAP. Thử lại theo snapshot mới khi chưa giải quyết lần cũ có thể làm mất khả năng giải thích chênh lệch. Nếu phải đổi S1 sang S2, giữ hai hồ sơ riêng cùng lý do đổi mốc; không viết đè báo cáo lỗi S1 bằng một kết quả S2 đẹp hơn.

Đối với batch, một phần hoàn tất không chứng minh toàn lát đã thay xong. Cần thông tin đủ về toàn bộ phạm vi được chia, trạng thái đọc đích sau cùng và cách công bố không cho downstream tiêu thụ một hỗn hợp các mốc. Bài không giả định từng batch đều là một giao dịch độc lập, cũng không giả định toàn flow là một giao dịch duy nhất.

### 7.3 Readback kiểm cả trong và ngoài lát

| Lớp kiểm | Trong P | Ngoài P |
|---|---|---|
| Tập khóa | Bằng A/B/C/D/F tại S1; không còn E | Bằng O1/O2/O3/O4 tại T0 |
| Uniqueness | Một dòng mỗi khóa đầy đủ | Không phát sinh hoặc mất bản sao |
| Payload | A=1100000 VND, C=12500 USD; các dòng khác đúng bảng | O1 vẫn 700000, không phải nguồn S1 750000 |
| Dòng 0/âm | D có mặt, B giữ -200000 | Không đổi dấu/đơn vị của dòng bảo vệ |
| Tổng | VND 1050000, USD 12500 | VND 1700000, USD 5000 |
| Dấu vết | S1/R1 và run được nối đúng phần đã cập nhật | Dấu vết cũ giữ nguyên theo hợp đồng bài |
| Kết luận | Chỉ đạt khi đủ mọi kiểm bắt buộc | Là cổng bắt buộc, không phải kiểm tùy chọn |

Metrics của transformation flow hỗ trợ đọc record count và các chỉ báo như số active trước/sau, số record ghi và việc dùng truncate. Các metric có ngữ nghĩa riêng; một số record ghi không phải số khóa nghiệp vụ mới. [SAP: Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md)

Dùng monitor để liên kết đúng lần chạy và thông điệp, không dùng nó thay readback. Tài liệu SAP lưu ý metric có thể chưa có ngay, có trường hợp không hiển thị record count, và không lấy lại metric cho các run lịch sử. Vì thế cần thu thập bằng chứng cần thiết đúng lúc theo quyền và chính sách lưu trữ, không biến metric thiếu thành 0. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

### 7.4 Không dùng SQL view transform như chỗ chèn lệnh dọn bảng

SQL view transform tạo kết quả bảng từ logic truy vấn hoặc table function phù hợp; nó có output structure và vòng đời cùng transformation flow. Tài liệu hướng dẫn SELECT/SQLScript không cho phép suy rằng có thể nhét một quy trình xóa lát tùy ý vào view để giải quyết target write scope. [SAP: SQL View in a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-an-sql-view-in-a-transformation-flow-775e0ab.md)

Để học, hãy kiểm hợp đồng kết quả bằng fixture. Để triển khai thật, chỉ dùng cơ chế được tài liệu đúng phiên bản, loại bảng và phạm vi quyền hỗ trợ; mọi hành động xóa, reset, đổi đích hay công bố cần đúng thẩm quyền và phương án được phê duyệt. Không có hành động đó nào được thực hiện trong bài này.

## 8. Sản phẩm mẫu: phiếu đánh giá phạm vi WRITE_SCOPE_08

### 8.1 Kết luận cho phương án hiện có

Đầu vào gồm YAML thiết kế giả định ghi `Initial Only`, filter P và target T_SHARED; bản mô tả target đề xuất `Delete All Before Loading=Yes`. Candidate C1 đúng năm dòng nhưng T_SHARED còn bốn dòng ngoài P. Người kiểm tra không cần chạy thật để xác định xung đột hợp đồng: đề xuất sở hữu toàn bộ bảng trong khi nhiệm vụ chỉ sở hữu một lát.

Phiếu đánh giá cần bác bỏ suy luận “filter đã giới hạn việc xóa”, không bác bỏ dữ liệu C1. C1 có thể đúng về biến đổi nhưng kế hoạch ghi vẫn sai về phạm vi. Chủ dữ liệu/vận hành cần chọn một thiết kế có ranh giới đích phù hợp và cách phục hồi/công bố được xác minh trước khi cân nhắc thực hiện.

Chuỗi đầu-cuối của bộ sản phẩm là: chốt hợp đồng P/S1/R1 và T0 → kiểm C1 năm khóa → so ba cách ghi không phù hợp với expected T1 → kiểm đặc tả thay lát và replay trong bộ nhớ → lập phiếu mục 8.3 → giữ HOLD vận hành vì chưa có thiết kế runtime đáp ứng ranh giới. Đầu ra gồm hợp đồng mục 3, bảng so sánh mục 4, oracle mục 6 và phiếu kết luận; không giả định đặc tả thay lát đã trở thành một tùy chọn SAP.

### 8.2 Các quyết định và lý do

| Quyết định thiết kế | Vì sao chọn | Bằng chứng dùng trong lab |
|---|---|---|
| Phạm vi P chứa đủ system/client/company/năm/kỳ | D100 ở kỳ khác/hệ thống khác là dòng hợp lệ phải được bảo vệ | A/O2/O4 có cùng document nhưng khóa đầy đủ khác nhau |
| Expected T1 nhập độc lập, không lấy lại từ kết quả UPSERT | Tránh thuật toán tự xác nhận E cũ là đúng | UPSERT replay ổn nhưng extra=1 |
| Kiểm ngoài P theo tập khóa và payload, không chỉ tổng | Clear-all cho P đúng nhưng làm mất bốn dòng | missing=4 khi so toàn expected T1 |
| Phân biệt business state với audit mỗi run | Chạy lại cần có dấu vết mà không nhân doanh thu | Hai run R101/R102, một business state T1 |
| Từ chối nguồn rỗng chưa xác nhận và kế hoạch cũ | Không biến lỗi đọc thành xóa, không ghi đè S2 bằng S1 | EMPTY_UNCONFIRMED và STALE_PLAN |

**Ngoại lệ:** Nếu không xác minh được P hoặc snapshot S1 đầy đủ, chưa được dùng công thức thay lát. Nếu chỉ hỗ trợ target load semantics không đáp ứng hợp đồng, giữ HOLD để xem lại thiết kế. Nếu người có quyền xác nhận muốn cập nhật cả VN20, đó là thay đổi phạm vi riêng với expected và phê duyệt mới, không âm thầm thêm O1=750000 vào phiếu này.

### 8.3 Biên bản có giới hạn bằng chứng

```text
Artifact: WRITE_SCOPE_08 / IN_MEMORY_ONLY
Contract: S4A/100/VN10/2026/2026-11 ; snapshot=S1 ; rule=R1
Target baseline: T0 ; generation=7 (lab marker, not SAP metadata)
Target initial: 9 rows / 9 keys
Candidate: 5 rows / 5 keys ; VND=1050000 ; USD=12500 minor
Protected outside: O1/O2/O3/O4 ; VND=1700000 ; USD=5000 minor
Expected T1: 9 rows / 9 keys ; VND=2750000 ; USD=17500 minor
Append model: HOLD ; duplicate copies=4 on first run
Upsert-only model: HOLD ; E remains outside expected key set
Clear-all model: HOLD ; 4 protected keys lost
Slice-replacement specification: PASS business fixture at S1
Replay same S1/R1/P: PASS business equality; audit may have another run
Actual SAP implementation: NOT_EXECUTED / NOT_VERIFIED
Operational write/publication: HOLD until authorized design evidence exists
```

Biên bản không nói “đã sửa transformation flow”, “đã xóa đúng lát” hoặc “đã có rollback”. Không có runtime nào được quan sát trong bài. Sản phẩm bàn giao là hợp đồng, ma trận sai khác, oracle và quyết định thiết kế, không phải chứng nhận tích hợp SAP.

### 8.4 Tiêu chí chấp nhận của bộ sản phẩm

| Given — Dữ kiện | When — Phép kiểm trên fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| T0 chín khóa, C1 đúng năm khóa, nhiệm vụ chỉ sở hữu P | Đánh giá Delete All Before Loading=Yes | HOLD thiết kế: clear-all làm mất O1–O4; không quy lỗi cho C1 |
| C1 cố định theo S1/R1, UPSERT đủ khóa | So lần đầu, replay và expected T1 | Business state lặp lại bằng nhau nhưng vẫn thừa E; HOLD ảnh đầy đủ |
| T0, C1, hợp đồng đủ và generation lab hợp lệ | Kiểm đặc tả thay lát cùng readback toàn expected | Chín khóa, VND2750000/USD17500 minor; A/B/C/D/F mới, O1–O4 giữ cut cũ; PASS fixture |
| T1 đúng, chính C1 được nhận lại với điều kiện phiên bản hợp lệ | So business state, audit và phần ngoài P riêng | Một business state T1; hai run có thể có hai bằng chứng, không nhân doanh thu |
| Candidate rỗng chưa xác nhận, hoặc kế hoạch generation 7 khi quan sát 8 | Kiểm cổng nguồn rỗng hoặc kế hoạch cũ | EMPTY_UNCONFIRMED hoặc STALE_PLAN trong lab; HOLD, không biến [] thành cho phép làm sạch |
| Oracle đạt nhưng runtime settings, writer và cách công bố chưa rõ | Lập phiếu bàn giao | PASS mô hình không mở cổng vận hành; SAP NOT EXECUTED, ghi owner và bằng chứng thiếu |

Các ca độc lập không cộng dồn; kết quả sau S2 không sửa lịch sử kết luận S1. Điều kiện chưa quan sát phải ghi thiếu bằng chứng, không điền PASS từ số kỳ vọng.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vì sao sai hoặc chưa đủ | Cách sửa trong thiết kế kiểm chứng |
|---|---|---|
| Filter tháng 11 nên chắc chỉ xóa tháng 11 | Nhầm nguồn đọc với target operation | Đọc target settings riêng; ghi rõ tập đích bị tác động |
| Chỉ so C1 có năm dòng | Bỏ qua T0 và phần ngoài lát | Tạo expected T1 và tập bảo vệ trước khi xét chế độ ghi |
| UPSERT chạy hai lần như nhau nên nghiệm thu | Tính chạy lặp không giải quyết E vắng khỏi ảnh mới | Ghi rõ chính sách khóa vắng, dùng kiểm thiếu/thừa khóa |
| Xóa toàn bộ rồi nạp lại lát | Mất các dòng không thuộc nhiệm vụ | Không chọn trước khi chứng minh quyền sở hữu toàn đích và ảnh dựng lại đầy đủ |
| Candidate bằng 0 được coi là yêu cầu làm rỗng | Có thể là lỗi filter/quyền/timeout | Phân biệt EMPTY_CONFIRMED với UNKNOWN; giữ cổng thay đổi |
| Dùng company/document làm khóa | O2/O4 có thể bị gộp với A | Kiểm duy nhất theo grain, đủ miền nguồn và kỳ |
| Bỏ dòng D vì amount=0 | Tổng vẫn đúng nhưng mất chứng từ | So tập khóa và hiện diện dòng 0 riêng |
| Dùng run ID làm khóa current-state | Nhận lại cùng snapshot thành dòng mới | Tách business key với audit theo run; đổi grain chỉ khi được yêu cầu |
| Chạy S1 rồi gọi nguồn S2 là replay | Đầu vào không cố định | Ghi snapshot/parameters/rule; đánh giá S2 bằng expected mới |
| Dùng simulation làm bằng chứng truncate an toàn | Simulation không tính truncate theo tài liệu SAP | Đánh giá write scope độc lập; chưa kiểm runtime thì ghi rõ |
| Tự reset watermark để chữa mọi lỗi | Thay đổi lịch sử nạp và ảnh hưởng bằng chứng khác | Chỉ lập kế hoạch được duyệt theo đúng nhánh delta, không thao tác thử |
| Thấy Failed nên đoán target không đổi | Chưa biết trạng thái đích sau gián đoạn | Readback có phép và xác định phần chưa biết trước quyết định phục hồi |
| Một flow không chạy song song với chính nó nên không cần kiểm writer | Có thể có đường ghi khác hoặc kế hoạch cũ | Xác định tất cả writer, phạm vi giao nhau và cơ chế phối hợp được xác minh |

## Bài thực hành

Các ca dưới đây độc lập, không cộng dồn thay đổi giữa bài. Chỉ dùng bảng/giấy hoặc JavaScript trong bộ nhớ.

### Bài 1. Hai phạm vi trong một đề xuất

**Đầu vào:** T0, C1 và đề xuất dùng target T_SHARED với `Delete All Before Loading=Yes`, filter đúng P.

**Yêu cầu:** Viết hai câu mô tả phạm vi đọc và phạm vi tác động của đề xuất. Tính số dòng/khóa và tổng tiền sau clear-all trong mô hình. Liệt kê các khóa bị mất ngoài P và kết luận có đáp ứng nhiệm vụ không.

### Bài 2. Replay ổn nhưng hợp đồng sai

**Đầu vào:** Áp UPSERT theo khóa đầy đủ cho T0 với C1, rồi áp C1 lần nữa.

**Yêu cầu:** Tính số dòng, VND/USD, khóa thừa so expected T1, và giải thích vì sao lần hai không đổi business state nhưng vẫn phải HOLD. Không thay hợp đồng ảnh đầy đủ thành lịch sử tích lũy.

### Bài 3. Count và tổng đều có thể đánh lừa

**Đầu vào:** Ca A lấy T1 đúng rồi bỏ D. Ca B lấy một bản T1 khác, tăng A thêm 100 VND và giảm F đi 100 VND. Không gộp A với B.

**Yêu cầu:** Tính số dòng/tổng từng ca, chỉ rõ kiểm nào phát hiện sai và số khóa thiếu hoặc payload đổi. Nêu vì sao không được chỉ dùng tổng VND/USD làm cổng chứng nhận.

### Bài 4. Không còn dòng hay chưa đọc được?

**Đầu vào:** P có năm dòng ở T0. Đợt E0 trả mảng rỗng do query timeout được phần mềm chuyển thành `[]`; đợt E1 có xác nhận ảnh P đầy đủ và rỗng, được người có thẩm quyền cho phép xét ảnh rỗng.

**Yêu cầu:** Ghi quyết định riêng E0/E1. Với E1 trong mô hình thay lát, tính số dòng đích, tổng và những dòng còn lại. Liệt kê bằng chứng tối thiểu còn thiếu nếu muốn gọi E0 là “nguồn rỗng”.

### Bài 5. Snapshot mới và kế hoạch cũ

**Đầu vào:** S2 ở mục 5.2 đã được chấp thuận trong lab trên generation 8. Kế hoạch S1 cũ vẫn mang `expectedGeneration=7`; trạng thái quan sát hiện có generation 8.

**Yêu cầu:** Tính tổng lát/toàn đích theo S2, chênh lệch VND so S1 và quyết định cho kế hoạch S1 cũ. Giải thích sự khác nhau giữa idempotence, thứ tự phiên bản và cơ chế chống writer xung đột; không gán generation lab cho API SAP.

### Bài 6. Soạn phiếu bàn giao không vượt bằng chứng

**Đầu vào:** Oracle PASS cho đặc tả thay lát; simulation sản phẩm chưa được chạy, target settings runtime chưa được xác minh và chưa biết có writer thứ hai hay không.

**Yêu cầu:** Viết phiếu ngắn có P/S1/R1, expected, kết luận mô hình, ba blocker vận hành và người cần cung cấp bằng chứng. Không viết rằng đã cập nhật SAP hoặc đã có giao dịch rollback.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.** Phạm vi đọc là P tại S1; tác động clear-all là toàn bộ nội dung T_SHARED trước khi nhận C1, không phải chỉ P. Kết quả năm dòng/năm khóa, VND=1050000, USD=12500 minor. Mất O1/O2/O3/O4; không đáp ứng nhiệm vụ vì phần ngoài P phải giữ nguyên. Candidate đúng không cứu được kế hoạch ghi sai.

**Bài 2.** Sau cả hai lần: mười dòng/mười khóa, VND=3050000, USD=17500; thừa E=300000 VND so T1. Phép UPSERT mô hình idempotent đối với C1 cố định, nhưng không thực hiện chính sách thay ảnh đầy đủ và loại khóa E vắng. Phải HOLD dữ liệu theo hợp đồng hiện tại.

**Bài 3.** A có tám dòng/tám khóa, VND=2750000, USD=17500 không đổi; thiếu một khóa D được phát hiện bằng kiểm hiện diện/so khóa. B có chín dòng/chín khóa, cùng hai tổng, nhưng A/F đổi payload: hai khóa sai thuộc tính. Cổng count bắt A nhưng không bắt B; tổng không bắt cả hai; cần so khóa và payload độc lập.

**Bài 4.** E0 UNKNOWN/HOLD: chưa có ảnh nguồn hợp lệ, không biến timeout thành lệnh làm rỗng; cần kết quả đọc có nguồn gốc, đúng scope/cut, đủ quyền và xác nhận coverage/completeness, không chỉ cờ thành công do ứng dụng tự đặt. E1 chỉ được xét theo hợp đồng đã cho: còn O1/O2/O3/O4, bốn dòng/bốn khóa, VND=1700000, USD=5000. Kết quả là mô hình, không xác nhận thao tác xóa thật hay khả năng khôi phục.

**Bài 5.** S2 trong P: VND=975000, USD=12500; toàn đích: chín khóa, VND=2675000, USD=17500. VND giảm 75000 so S1. Kế hoạch S1 cũ bị STALE_PLAN vì 7 khác 8, phải đọc lại tình trạng và xin quyết định đúng phiên bản, không ghi đè S2. Idempotence chỉ nói nhận lại cùng đầu vào; không bảo đảm thứ tự snapshot đúng hoặc ngăn một writer khác. Generation chỉ là cổng mô phỏng, chưa triển khai khóa thực tế.

**Bài 6.** Có thể ghi: “P=S4A/100/VN10/2026/2026-11, S1/R1; expected chín khóa, VND2750000/USD17500 minor; đặc tả thay lát PASS trong bộ nhớ; vận hành HOLD. Chưa liên kết target setting với runtime; chưa xác minh writer/phối hợp; chưa có bằng chứng phục hồi/công bố không nửa chừng. Chủ flow xác nhận phiên bản/mapping/settings; chủ đích và vận hành xác nhận phạm vi ghi, writer và phương án bảo vệ. SAP runtime NOT EXECUTED.” Không dùng simulation chưa chạy hoặc oracle để điền các bằng chứng thiếu.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời trước khi mở đáp án; không cần thao tác SAP.

1. Trong bốn phạm vi ở mục 1, filter mô tả trực tiếp điều gì và target settings còn phải chứng minh điều gì?
2. Vì sao không thêm currency hoặc run ID vào khóa current-state chỉ để không còn báo trùng? Khi nào thay khóa mới hợp lệ?
3. Delta không có B vì B không đổi. Vì sao không thể dùng danh sách ấy làm ảnh đầy đủ để thay P dù mọi dòng nhận đều thuộc P?
4. Hàm JavaScript trả mảng mới trong một lần gọi. Điều đó chưa chứng minh điều gì về một cơ chế ghi thực tế có consumer đọc đồng thời?
5. Vì sao business state và fullState có cut được dùng cho hai mục đích khác nhau? Ngoài P cần giữ bằng chứng nào theo hợp đồng bài?
6. Kiểm generation khớp trước khi chờ vài phút có đủ chống writer khác không? Ranh giới bảo vệ nào phải được xác minh?
7. Number of Records bằng 5 và Completed có đủ ký rằng T1 có chín khóa, bốn dòng ngoài P không đổi không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

**Câu 1.** Filter chọn dòng đầu vào tạo kết quả. Target settings, T0 và quyền sở hữu phải chứng minh phần có thể thêm, đổi hoặc mất; cùng C1 đúng vẫn có thể tạo nhiều trạng thái đích khác nhau. Chỉ sau readback mới xác định phạm vi được chứng nhận.

**Câu 2.** Currency là payload; thêm vào khóa có thể giữ cả bản sai tiền tệ thay vì phát hiện thay đổi. Run ID thuộc audit; thêm vào khóa current có thể tạo giao dịch mới mỗi lần nhận lại. Chỉ thay khóa khi grain và hợp đồng sản phẩm thực sự thay đổi, được giải trình và chấp thuận, không phải để che va chạm.

**Câu 3.** Không được gửi trong delta không có nghĩa đã biến mất khỏi ảnh hiện tại. B vẫn phải có trong P; dùng tập thay đổi làm ảnh đầy đủ sẽ loại B sai. Cần đúng cơ chế delta được hỗ trợ hoặc ảnh đầy đủ có bằng chứng, không đổi nhãn đầu vào.

**Câu 4.** Hàm đồng bộ không mô phỏng trạng thái trung gian, transaction boundary, lỗi commit, nhiều batch, quyền, retention hay recovery. Tính nguyên tử của biểu thức mảng không chứng minh consumer không thấy ảnh nửa chừng trên tenant; cần thiết kế và kiểm chứng riêng được phép.

**Câu 5.** Business state so khóa/currency/giá trị để kiểm không nhân tác động khi replay. FullState còn so cut, giúp kiểm ngoài P vẫn mang ảnh cũ theo hợp đồng, kể cả khi tiền trùng. Audit có thể ghi thêm run nhưng không đổi grain hoặc tự thay cut của dòng bảo vệ.

**Câu 6.** Không. Writer khác có thể thay đích giữa phép kiểm và lúc áp kế hoạch. Cần cơ chế phối hợp hoặc kiểm phiên bản có hiệu lực bao trùm khoảng quyết định–áp dụng và mọi writer giao nhau. Marker generation lab chỉ minh họa cổng từ chối, chưa là khóa hay API SAP.

**Câu 7.** Không. Record ghi là metric vận hành, không phải tập khóa cuối. UPSERT và clear-all cùng nhận C1 nhưng có thể còn E hoặc mất O1–O4. Phải readback đúng snapshot, so trong/ngoài P, uniqueness và payload; Completed không thay expected độc lập.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt phạm vi đọc, đầu ra, tác động đích và phạm vi chứng nhận.
- [ ] Chốt grain và khóa đủ miền nguồn; mã company/document/item không mất số 0 đầu.
- [ ] Biết bảng đích chứa những lát nào và ai sở hữu phần ngoài phạm vi nhiệm vụ.
- [ ] Snapshot, rule và tham số cố định nếu đang kiểm replay; S2 có expected riêng nếu nguồn đổi.
- [ ] Khóa vắng có chính sách rõ, không tự gán nghĩa xóa từ filter hoặc quyền đọc.
- [ ] Candidate rỗng được phân biệt với query lỗi và phải có chấp thuận ảnh rỗng theo hợp đồng.
- [ ] Primary key/mapping/load settings thực tế đã được kiểm theo loại space/table đúng phiên bản.
- [ ] Không hiểu Delete All Before Loading thành thay lát, không hiểu UPSERT thành loại khóa vắng.
- [ ] Expected nhập độc lập, kiểm count/khóa/payload/dòng 0 và tổng riêng currency.
- [ ] Phần ngoài P được kiểm giữ nguyên cả dữ liệu và dấu vết theo hợp đồng.
- [ ] Có kiểm kế hoạch cũ, writer giao nhau, trạng thái gián đoạn và điều kiện phục hồi/công bố.
- [ ] Biên bản tách PASS fixture với SAP runtime chưa kiểm, không có bí mật hay thao tác thật.

## 9. Ghi nhớ

Bộ lọc quyết định dữ liệu đi vào phép biến đổi; chế độ ghi quyết định ảnh hưởng lên đích. Muốn chạy lại an toàn phải chốt cả hai, cùng chính sách khóa vắng, snapshot và bằng chứng bảo toàn ngoài phạm vi. Một phép chạy lặp ổn định vẫn có thể tạo trạng thái sai; một output đúng cũng có thể được ghi theo cách làm mất dữ liệu khác.

Bài hoàn tất khi người học giải thích được vì sao APPEND, UPSERT và clear-all cùng nhận C1 nhưng không cùng đáp ứng hợp đồng, tự tính được T1, và biết giữ HOLD khi chưa có cách hiện thực đúng ranh giới trên môi trường được phép.

## Tài liệu tham khảo

Nguồn SAP chính thức được mở và đối chiếu ngày **17/12/2026**. Hành vi sản phẩm cần kiểm lại theo release, loại space/table, nguồn và quyền. WRITE_SCOPE_08, P, các snapshot, generation, hàm thay lát, số tiền và ngưỡng quyết định là thiết kế học tập, không phải dữ liệu chuẩn hay bảo đảm do SAP cung cấp.

1. [Create or Add a Target Table to a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md): tác động Delete All Before Loading, primary key và UPSERT; điều kiện riêng của loại đích.
2. [Creating a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/creating-a-transformation-flow-f7161e6.md): load type, nguồn/đích và vòng đời một lần chạy.
3. [Watermarks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/watermarks-890897f.md): ý nghĩa watermark và tác động reset đối với nhánh delta/bằng chứng remediation.
4. [Explore Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/explore-transformation-flows-7588192.md): phạm vi simulation, không lưu đích và giới hạn không tính truncate.
5. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt bản design-time và runtime.
6. [Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md): ý nghĩa các metric record count và truncate.
7. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): run details, log và giới hạn khả dụng của metric.
8. [Create an SQL View in a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-an-sql-view-in-a-transformation-flow-775e0ab.md): vai trò view transform và output structure, không phải giao thức dọn bảng đích tùy ý.
