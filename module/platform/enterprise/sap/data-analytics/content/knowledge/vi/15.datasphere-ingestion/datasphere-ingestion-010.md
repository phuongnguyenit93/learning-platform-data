# Đối chiếu độ mới của bản sao với thời điểm nguồn

> **Trọng tâm bài học:** Độ mới của bản sao phải đo tại điểm consumer thực sự đọc, không phải tại mốc gói cuối đến buffer hay lúc monitor đổi trạng thái. **Nguyên tắc cốt lõi:** Chỉ chứng nhận cutoff khi phạm vi, bằng chứng nguồn, tính liên tục và readback cùng khớp; đúng ở một mốc cũ không có nghĩa đủ mới khi tiêu thụ.

## Mục tiêu học tập

- Phân biệt thời điểm nghiệp vụ, thay đổi nguồn, vận chuyển, merge và quan sát tại consumer.
- Tính tuổi mốc bao phủ, tuổi chuẩn nguồn và khoảng nguồn chưa được bao phủ theo cùng instant và phạm vi.
- Kiểm chứng cutoff bằng tập khóa/payload độc lập, bao gồm xóa, dòng bằng 0 và khoảng hở sự kiện.
- Phát hiện kết luận sai từ MAX timestamp, status Active hoặc buffer vừa được cập nhật.
- Xử lý nguồn không đổi, timezone, độ lệch clock và nhiều object bằng kết luận có giới hạn bằng chứng.
- Lập hồ sơ PASS/HOLD/UNKNOWN có đầu vào, điều kiện nghiệm thu và owner kiểm tra lại mà không can thiệp SAP thật.

Một báo cáo doanh thu có thể trả kết quả rất nhanh nhưng đang đọc dữ liệu cũ. Một replication flow có thể đang Active, delta gần nhất đã hoàn tất, thậm chí inbound buffer vừa nhận dữ liệu, nhưng tập mà báo cáo truy vấn vẫn chưa chứa thay đổi đó. Ngược lại, chứng từ lâu không phát sinh thay đổi không có nghĩa bản sao bị chậm.

Trong chương **Luồng nạp Datasphere** của module **SAP_DATA_ANALYTICS**, bài này giải quyết câu hỏi: **tại thời điểm đọc báo cáo, bản sao đã phản ánh nguồn đến mốc nào, chứng minh bằng gì, và còn thiếu phần nào?** Kết quả cần tạo là một biên bản độ mới có phạm vi, mốc thời gian, bằng chứng dữ liệu và quyết định rõ ràng, không chỉ một ảnh màn hình xanh.

Phạm vi gắn với việc xây dựng, kiểm chứng báo cáo và sản phẩm dữ liệu từ chứng từ SAP; kiến thức này dùng khi nối dữ liệu trích xuất CDS vào SAP Datasphere, rồi cung cấp cho BW/4HANA, SAP Business Data Cloud hoặc SAP Analytics Cloud. Bài không hướng dẫn lại thiết lập connection, tạo replication flow hay xây mô hình báo cáo.

**Ranh giới thực hành:** Mọi object, mã chứng từ, thời điểm và số tiền bên dưới đều tổng hợp. JavaScript chỉ đọc các mảng khai báo trong bộ nhớ, tính toán và in kết quả; không kết nối SAP, không đọc log thật, không gọi API, không ghi file hoặc cơ sở dữ liệu, không deploy, chạy flow, merge hay thay cấu hình. Các thao tác quan sát SAP được trình bày như kế hoạch kiểm chứng trong môi trường được cấp quyền, không phải những thao tác đã thực hiện.

## 1. Độ mới phải có hợp đồng trước khi có con số

### 1.1 Xác định đúng sản phẩm và đúng lớp dữ liệu

Câu “dữ liệu mới lúc 10:10” thiếu ít nhất bốn thông tin:

- Mới ở nguồn, đã vận chuyển, đã được bảng đích nhìn thấy hay đã lên báo cáo?
- Mốc 10:10 dùng múi giờ nào và đo sự kiện gì?
- Phạm vi nào: một object, một company, một kỳ hay toàn bộ mô hình?
- Dữ liệu đến mốc ấy đã được đối chiếu đầy đủ hay chỉ có một dòng mang timestamp mới nhất?

Lập hợp đồng dưới đây trước khi chọn metric. Đây là hợp đồng của bài tập, **không phải metadata mặc định của một CDS chuẩn hay trường sẵn có trên mọi SAP connector**.

| Thành phần | Quy ước của tình huống |
|---|---|
| Sản phẩm | Bản sao dòng chứng từ phục vụ báo cáo kiểm soát |
| Object tổng hợp | `SYN_JOURNAL_ITEM`, nguồn `S4_TRAIN`, client `100` |
| Phạm vi | Company `C100`, fiscal year `2026`, kỳ nghiệp vụ `2026-12` |
| Grain | Một dòng chứng từ theo system, client, company, fiscalYear, document, item |
| Payload kiểm tra | Currency, signedMinor và lastChange; currency không bị ghép vào khóa để che đổi tiền tệ |
| Dấu và đơn vị | Số nguyên có dấu theo đơn vị nhỏ nhất đã thống nhất cho từng currency; không cộng VND với USD |
| Điểm tiêu thụ | Tập readback từ đúng bảng hoặc view mà consumer được chỉ định đọc |
| Độ mới chấp nhận | Tuổi mốc bao phủ đã chứng minh không quá 180 giây, tính tại thời điểm đọc |
| Độ mới bằng chứng nguồn | Quan sát nguồn dùng làm chuẩn không cũ quá 180 giây |
| Cổng tính đúng | Đúng tập khóa và payload ở mốc đã chứng minh; không lặp khóa, không có khoảng hở chưa xử lý |
| Kết luận khi thiếu bằng chứng | UNKNOWN/HOLD, không gán giá trị thiếu thành 0 giây |

Ngưỡng 180 giây là **SLA giả định của tình huống**, không phải cam kết hiệu năng của SAP. Nhóm nghiệp vụ phải xác nhận ngưỡng cho sản phẩm thật, kèm giờ hoạt động, phạm vi và cách xử lý ngoại lệ. Một báo cáo cuối ngày có thể có hợp đồng khác báo cáo điều hành trong ngày.

### 1.2 Có hai câu hỏi khác nhau

**Đúng tại mốc đã bao phủ:** Bản sao có đúng trạng thái nguồn ở một mốc đã xác định không?

**Đủ mới tại thời điểm tiêu thụ:** Mốc đó cách thời điểm đọc bao lâu và có nằm trong giới hạn được chấp nhận không?

Một bản sao đúng hoàn toàn lúc 08:00 vẫn có thể không đủ mới lúc 10:00. Một tập có timestamp 09:59 cũng có thể thiếu chứng từ 09:50. Phải kiểm cả hai câu hỏi; không dùng câu trả lời của câu này thay cho câu kia.

Nếu hợp đồng yêu cầu “khớp toàn bộ nguồn tại cutoff gần nhất” thay vì cho phép độ trễ có giới hạn, thêm cổng parity ở cutoff đó. Đừng tự đổi một hợp đồng bounded-lag thành yêu cầu bắt kịp tuyệt đối, cũng đừng dùng bounded-lag để nới một yêu cầu chốt sổ.

## 2. Phân biệt các đồng hồ trong một đường nạp

### 2.1 Bộ từ vựng tối thiểu

| Ký hiệu | Ý nghĩa trong bài | Không được đánh đồng với |
|---|---|---|
| `t_business` | Ngày/kỳ nghiệp vụ của chứng từ | Thời điểm commit thay đổi |
| `t_source(e)` | Thời điểm thay đổi e có hiệu lực tại nguồn theo hợp đồng đo | Giờ máy chạy phép kiểm tra |
| `t_received(e)` | Khi lớp nhận đích ghi nhận thay đổi e | Khi consumer chắc chắn đọc được e |
| `t_merge_end(e)` | Mốc hoàn tất tác vụ merge có chứa e, nếu đường nạp có lớp này | Phép đọc consumer hoặc bảo đảm cache đã hết hạn |
| `Q` | Thời điểm bắt đầu phép đọc được dùng làm quan sát | Giờ kết thúc flow hoặc giờ mở màn hình |
| `S` | Cutoff nguồn đã được bằng chứng nguồn xác nhận bao phủ | MAX timestamp của một dòng tùy ý |
| `W` | Cutoff nguồn mà tập readback đã được đối chiếu, chứng minh bao phủ | Timestamp nhận gói cuối hoặc số sequence lớn nhất |

`W` là **kết quả kiểm chứng do tình huống định nghĩa**, không phải tên một cột SAP có thể lấy ở mọi replication flow. Trong bài, manifest tổng hợp, prefix sự kiện và snapshot độc lập giúp tính `W`. Áp dụng thật phải chứng minh semantics tương đương cho nguồn, object và cơ chế trích xuất được dùng. Nếu chưa có, ghi chưa xác định, không tự chế watermark.

`lastChange` trên từng dòng chỉ là một thuộc tính trong fixture. Không mặc định một trường ChangedAt bất kỳ là thời điểm commit, không mặc định nó cập nhật khi xóa, và không mặc định nó có thứ tự toàn cục. Cần hợp đồng với chủ nguồn về định nghĩa, timezone, độ phân giải, null và việc sửa hồi tố.

### 2.2 Chỉ số dùng trong biên bản

Khi các mốc cùng phạm vi, cùng hệ quy chiếu thời gian và có `W ≤ S ≤ Q`:

```text
coverageAgeSeconds      = Q - W
sourceObservationAgeSec  = Q - S
uncoveredSourceSpanSec   = S - W

coverageAgeSeconds = sourceObservationAgeSec + uncoveredSourceSpanSec
```

- **Tuổi mốc bao phủ** cho biết bản sao đã được chứng minh đến đâu so với lúc tiêu thụ. Đây là chỉ số ngưỡng của bài.
- **Tuổi quan sát nguồn** cho biết chuẩn so sánh còn mới đến mức nào. Chuẩn cũ khiến kết luận “hiện tại” không đủ căn cứ.
- **Khoảng nguồn chưa được bao phủ** đo chênh lệch hai cutoff, không phải số dòng chưa nạp, cũng không phải độ trễ của mọi sự kiện.

Các giá trị này là chênh thời gian giữa **cutoff**, không phải kết quả lấy trung bình timestamp trên các dòng. `S-W=240` giây không có nghĩa mọi dòng bị chậm 240 giây; có thể chỉ hai thay đổi nằm trong đoạn đó.

Không âm thầm dùng `max(0, Q-W)` để biến mốc tương lai thành độ trễ 0. `W>Q`, `S>Q` hoặc `W>S` là tín hiệu cần kiểm semantics, clock và phạm vi. Giữ UNKNOWN cho kết luận thời gian cho đến khi giải thích được.

### 2.3 Độ trễ một sự kiện là một phép đo khác

Với sự kiện e thực sự được quan sát ở cả hai đầu:

```text
transportSeconds(e)       = t_received(e) - t_source(e)
bufferToMergeSeconds(e)   = t_merge_end(e) - t_received(e)
mergeToReadSeconds(e)     = Q_positive - t_merge_end(e)
sourceToObservedRead(e)   = Q_positive - t_source(e)
```

Chỉ cộng các thành phần khi chúng thuộc **cùng sự kiện, cùng đường nạp** và định nghĩa mốc phù hợp. Không lấy transport của e1 cộng merge của e2 rồi gọi là độ trễ end-to-end. Không nhân thời gian một sự kiện đại diện cho toàn bộ partition hay toàn bộ ngày.

Nếu chỉ thăm dò bằng hai phép đọc, thường chỉ có **khoảng giới hạn của lần đầu nhìn thấy**. Dòng chưa hiện ở lần đọc trước và đã hiện ở lần sau không cho biết chính xác nó xuất hiện vào giây nào ở giữa. Mốc hoàn tất tác vụ giúp điều tra nhưng vẫn không thay phép đọc consumer, đặc biệt khi còn view persistence hoặc cache phía sau.

Sơ đồ sau là **luồng kiểm chứng**, không phải sơ đồ triển khai hay các nút đã bấm trên SAP. Nhánh buffer/merge chỉ được thêm khi đúng topology file-space ở mục 3.3.

```mermaid
flowchart TD
    A["Chốt consumer phạm vi và SLA"] --> B["Xác minh cutoff nguồn và clock"]
    B --> C{"Bằng chứng đủ mới và có nghĩa?"}
    C -- Chưa --> U["UNKNOWN: ghi phần thiếu và owner"]
    C -- Có --> D["Nối run object và lớp nhận được phép xem"]
    D --> E["Nếu có: tách buffer khỏi bảng đã merge"]
    E --> F["Đọc consumer và so snapshot độc lập"]
    F --> G{"Đủ khóa payload và continuity?"}
    G -- Không --> H["HOLD: giữ phát hiện dữ liệu"]
    G -- Có --> I["Tính tuổi W tuổi S và khoảng S trừ W"]
    I --> J{"Đạt hợp đồng thời gian?"}
    J -- Không --> K["HOLD_STALE: đúng mốc cũ nhưng chưa đủ mới"]
    J -- Có --> L["PASS đúng cutoff và phạm vi đã chứng minh"]
    U --> M["Lưu hồ sơ riêng và điều kiện kiểm lại"]
    H --> M
    K --> M
    L --> M
```

## 3. Đọc bằng chứng SAP đúng nghĩa

### 3.1 Trạng thái và metric là bằng chứng vận hành

SAP cung cấp run details và metric theo object trong Data Integration Monitor. Các trường như Delta Started At, Delta Completed At và Delta Records Count mô tả lần truyền delta; chúng không phải timestamp commit nguồn của mọi dòng. Dùng run/object/partition đúng lần quan sát để nối chuỗi bằng chứng, rồi kiểm readback dữ liệu. [SAP: Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md)

Một flow Initial and Delta có thể tiếp tục ở trạng thái Active. Danh sách monitor còn có nhịp cập nhật riêng; khi cần trạng thái gần thời điểm kiểm tra, mở run details được phép thay vì suy từ danh sách cũ. Cả Active lẫn Completed đều không thay kết quả đối chiếu khóa và payload. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

Bảng phân biệt:

| Bằng chứng | Dùng để trả lời | Chưa đủ để trả lời |
|---|---|---|
| Run start/end, status | Lần vận hành nào đã bắt đầu/kết thúc | Có đủ mọi thay đổi đến cutoff nghiệp vụ không |
| Metric object/partition | Thành phần nào đang truyền hoặc gặp lỗi | Tập consumer đã đúng grain và tiền tệ không |
| Delta completed và operation count | Lần truyền có kết quả vận hành gì | Không có khoảng hở, dòng trùng hoặc payload sai |
| Readback đúng object/mốc | Consumer đang thấy tập nào | Nguồn sau cutoff đó có thay đổi gì nếu chưa quan sát |
| Chuẩn nguồn và hợp đồng cutoff | Tập nào được kỳ vọng ở mốc nào | Đích đã nhận và hiển thị tập đó chưa |

Không chuyển metric trống thành 0 operation. Khi metric chưa hiển thị, không có quyền đọc hoặc không truy hồi được, ghi đúng nguyên nhân và dùng nguồn bằng chứng hợp lệ khác nếu có. Không yêu cầu quyền quản trị rộng chỉ để điền một ô báo cáo.

### 3.2 Chu kỳ delta không bằng SLA nhìn thấy dữ liệu

Run settings cho phép delta theo khoảng hoặc theo lịch. SAP nêu rằng ở chế độ theo khoảng, khoảng kế tiếp bắt đầu sau khi thay đổi của khoảng trước đã được sao chép; vì vậy chu kỳ được cấu hình không đồng nghĩa mọi thay đổi xuất hiện ở consumer trong đúng từng ấy phút. [SAP: Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md)

Từ góc nhìn kiểm chứng, ghi cấu hình có hiệu lực, thời gian chờ, thời gian truyền và lớp phía sau. Ví dụ một nhịp ngắn vẫn không bù được partition bị kẹt hoặc merge chưa hoàn tất. Đây là suy luận thiết kế kiểm soát từ đường đi dữ liệu, không phải một công thức tính SLA chính thức cho mọi SAP source.

Bài này không yêu cầu chỉnh delta interval, chạy lại flow hay tăng tài nguyên. Nếu phát hiện stale, giao bằng chứng cho đúng owner đánh giá nguyên nhân và hành động trong phạm vi được duyệt; không dùng thay đổi cấu hình như phép thử mù.

### 3.3 Trường hợp riêng: file space có inbound buffer và merge

**Chỉ với replication flow được tạo trong file space, xét đường nạp Initial and Delta vào local table (file):** dữ liệu mới có thể đang ở inbound buffer nhưng chưa được merge vào bảng consumer đọc. Tài liệu SAP mô tả Merge Data Automatically mặc định tắt khi tạo flow mới với đích SAP Datasphere và kiểu nạp này; nếu tắt, dữ liệu chờ merge thủ công hoặc theo lịch riêng. Không suy rộng mô tả đó thành kiến trúc của mọi đích standard-space/HANA. [SAP: Creating a Replication Flow, Merge Data Automatically](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md?plain=1#L1623-L1635)

Monitor Local Tables (Files) tách thông tin cập nhật bảng khỏi thông tin buffer, gồm Buffer Merge Status, Buffer Last Updated và các chỉ báo buffer. Chúng giúp định vị dữ liệu đang chờ; một buffer vừa cập nhật không tự chứng minh bảng truy vấn đã cập nhật. [SAP: Monitoring Local Tables (File)](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-local-tables-file-6b2d007.md)

Vì vậy biên bản phải ghi rõ space type, loại target và điểm readback. Trong fixture bên dưới, lớp buffer và merge được đưa vào để minh họa đúng nhánh file-space này. Với đường nạp khác, bỏ hoặc thay lớp không tồn tại theo tài liệu thực tế; vẫn phải xác minh điểm nhìn thấy ở consumer, không tự gán tên metric.

### 3.4 Khả năng hỗ trợ phải được xác nhận trước

Nguồn và đích đều phải hỗ trợ load type đã chọn, với các điều kiện riêng theo connection, object và space type. Không dùng một fixture thành công làm bằng chứng CDS/ODP bất kỳ hỗ trợ delta. [SAP: Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md)

Nếu chưa biết capability, ghi UNVERIFIED và yêu cầu người có quyền xác nhận bằng tài liệu đúng phiên bản. Bài chỉ đánh giá độ mới sau khi đường nạp hợp lệ đã được giả định, không cấp quyền tạo hay vận hành đường nạp đó.

## 4. Fixture: buffer đã mới, bảng báo cáo vẫn cũ

### 4.1 Đường cơ sở và manifest nguồn

Toàn bộ thời điểm chuẩn dùng ngày **17/12/2026 theo UTC**. Bảng có đủ sáu thành phần khóa ở mục 1. Để dễ đọc, dùng nhãn A–E thay cho document; mỗi document có item `001`. `signedMinor` là số nguyên theo đơn vị nhỏ nhất của currency đã thống nhất.

Snapshot nguồn ban đầu, trước sự kiện 1:

| Nhãn | Document | Currency | signedMinor | lastChange UTC |
|---|---|---|---:|---|
| A | `0000000101` | VND | 1000 | 09:50:00Z |
| B | `0000000102` | VND | -200 | 09:52:00Z |
| C | `0000000103` | USD | 1250 | 09:55:00Z |

Bằng chứng nguồn tổng hợp `SRC-MANIFEST-01` xác nhận sự kiện có thứ tự như sau. Sequence là **giả định toàn cục của fixture**, không phải cột CDC do SAP bảo đảm cho mọi object.

| Seq | Sự kiện | t_source UTC | Nội dung |
|---:|---|---|---|
| 1 | U A | 10:00:00Z | A đổi từ 1000 thành 1100 VND; after-image, không cộng thêm 1100 |
| 2 | I D | 10:02:00Z | D/document `0000000104`, item `001`, VND=2000 |
| 3 | D B | 10:04:00Z | Xóa kỹ thuật B khỏi tập active; không tạo một dòng tiền đối dấu |
| 4 | U C | 10:06:00Z | C đổi từ 1250 thành 1300 USD |
| 5 | I E | 10:08:00Z | E/document `0000000105`, item `001`, VND=0 |

Quan sát nguồn tại `S0=10:08:00Z` xác nhận prefix 1–5 đầy đủ trong phạm vi. Không dùng ngày posting để sắp thứ tự thay đổi; một chứng từ kỳ trước vẫn có thể được điều chỉnh ở thời điểm hiện tại.

Tập nguồn kỳ vọng tại S0 được khai báo **độc lập** để đối chiếu, không dựng chuẩn bằng chính hàm cập nhật đang được kiểm tra:

| Nhãn active | Currency | signedMinor | lastChange UTC |
|---|---|---:|---|
| A | VND | 1100 | 10:00:00Z |
| C | USD | 1300 | 10:06:00Z |
| D | VND | 2000 | 10:02:00Z |
| E | VND | 0 | 10:08:00Z |

Kỳ vọng: **4 khóa active**, VND=3100, USD=1300. B đã bị xóa; E bằng 0 nhưng vẫn là một khóa bắt buộc. Không gộp VND/USD thành 4400 rồi gọi là tổng tiền nghiệp vụ.

### 4.2 Quan sát Q0: nguồn mới, buffer mới, readback chưa mới

Giả định một replication flow hợp lệ trong **file space**, Initial and Delta vào local table (file). Sự kiện 4 và 5 đã đến inbound buffer lúc `10:08:30Z`, nhưng chưa được merge ở lần kiểm tra đầu.

| Bằng chứng tổng hợp tại Q0 | Giá trị |
|---|---|
| Thời điểm readback Q0 | 10:10:00Z |
| Chuẩn nguồn S0 | Prefix 1–5, cutoff 10:08:00Z |
| Buffer được xác nhận đã nhận | Sự kiện 4 và 5, nhận lúc 10:08:30Z |
| Prefix đối chiếu được từ bảng consumer | 1–3, cutoff W0=10:04:00Z |
| Bảng consumer đang trả | A=1100 VND, C=1250 USD, D=2000 VND; chưa có E |
| Kết luận tính đúng tại W0 | Khớp snapshot prefix 3 |
| Kết luận so nguồn S0 | Thiếu E; C còn payload cũ |

Các phép tính:

```text
coverageAgeSeconds     = 10:10:00 - 10:04:00 = 360
sourceObservationAgeSec= 10:10:00 - 10:08:00 = 120
uncoveredSourceSpanSec = 10:08:00 - 10:04:00 = 240
360 = 120 + 240
```

Tuổi quan sát nguồn 120 giây nằm trong ngưỡng 180. Tuổi bao phủ 360 giây vượt ngưỡng. **HOLD_STALE:** bản sao đúng tại mốc cũ nhưng chưa đủ mới cho SLA của bài. Tập consumer có 3 khóa, tổng VND=3100 và USD=1250. Chỉ so VND sẽ bỏ qua cả E bằng 0 lẫn cập nhật C ở USD.

Timestamp nhận buffer là 10:08:30. Lấy `Q0 - 10:08:30 = 90` giây rồi ghi “độ trễ báo cáo 90 giây, PASS” là sai lớp đo. 90 giây chỉ là tuổi quan sát nhận buffer đó; không chứng minh sự kiện đã có mặt trong bảng.

### 4.3 Quan sát Q1: đã nhìn thấy thay đổi và đã làm mới chuẩn nguồn

Các dữ kiện mới, độc lập với kết luận Q0:

- Tác vụ merge tổng hợp có mốc hoàn tất `10:11:20Z`.
- Readback Q1 bắt đầu `10:11:30Z`, trả đúng A=1100 VND, C=1300 USD, D=2000 VND, E=0 VND.
- Quan sát nguồn mới `SRC-MANIFEST-02` xác nhận **không có thay đổi thêm sau seq 5 đến cutoff S1=10:11:00Z**.
- Readback đã khớp toàn bộ snapshot đó; bằng chứng liên tục cho phép chứng nhận W1=10:11:00Z trong **phạm vi fixture**.

Khi ấy:

```text
coverageAgeSeconds     = 10:11:30 - 10:11:00 = 30
sourceObservationAgeSec= 10:11:30 - 10:11:00 = 30
uncoveredSourceSpanSec = 0
```

Kết luận Q1 là **PASS cho dữ liệu tổng hợp tại cutoff 10:11:00Z**. Nó không chứng nhận các thay đổi có thể xuất hiện từ 10:11:00 đến 10:11:30, không chứng nhận một tenant SAP thật, và không sửa lại lịch sử Q0 thành PASS.

Nếu chỉ dùng lại chuẩn S0 lúc 10:08:00 tại Q1, tuổi chuẩn đã là 210 giây, vượt ngưỡng 180. Khi chưa làm mới chuẩn hoặc có bằng chứng tương đương, không thể tuyên bố bản sao đủ mới “hiện tại”. Ghi UNKNOWN về freshness, dù vẫn có thể kết luận tập readback khớp snapshot S0.

### 4.4 Tách độ trễ của riêng sự kiện 5

| Thành phần của e5 | Phép trừ | Kết quả |
|---|---|---:|
| Nguồn đến buffer | 10:08:30 − 10:08:00 | 30 giây |
| Buffer đến mốc merge kết thúc | 10:11:20 − 10:08:30 | 170 giây |
| Merge kết thúc đến readback dương | 10:11:30 − 10:11:20 | 10 giây |
| Nguồn đến readback dương | 10:11:30 − 10:08:00 | 210 giây |

`30+170+10=210`. Đây là phân rã theo các mốc tổng hợp, không phải phép đo độ trễ từng CPU/task và không phải bảo đảm consumer nhìn thấy ngay khi merge hoàn tất.

Vì Q0 chưa thấy E lúc 10:10:00 và Q1 đã thấy E lúc 10:11:30, thời điểm lần đầu E có thể nhìn thấy ở điểm truy vấn nằm trong **(10:10:00, 10:11:30]**, dưới giả định hai phép đọc nhất quán theo phạm vi được nêu. Độ trễ từ nguồn đến lần đầu nhìn thấy tương ứng nằm trong **(120, 210] giây**. Không ghi “độ trễ chính xác 210 giây”; 210 là độ trễ đến **lần quan sát dương**.

## 5. Vì sao MAX timestamp không phải watermark đầy đủ

### 5.1 Xóa và dòng 0 phá phép đo ngây thơ

Tại Q0, các dòng active có lastChange lớn nhất là D=10:02:00, trong khi đã đối chiếu được sự kiện xóa B ở 10:04:00. Lấy MAX(lastChange) sẽ nói mốc mới nhất là 10:02, bỏ qua một thay đổi hợp lệ không còn tồn tại thành dòng.

Tại Q1, MAX(lastChange)=10:08:00 do E. Nhưng chuẩn nguồn mới xác nhận không thay đổi thêm đến 10:11:00, nên mốc bao phủ đã chứng minh là 10:11:00. MAX làm tuổi dữ liệu thành 210 giây và có thể gây báo động giả, trong khi tuổi bao phủ chỉ 30 giây.

Ngược lại, một đích sai có thể giữ E với timestamp 10:08 và bỏ mất D ở 10:02. MAX vẫn mới nhưng dữ liệu thiếu. Timestamp lớn nhất chỉ chứng minh **có ít nhất một dòng** đạt mốc đó, không chứng minh mọi thay đổi trước đó đã đến.

### 5.2 Prefix liên tục quan trọng hơn sequence lớn nhất

Giả sử các sự kiện nhìn thấy là `{1,3,4,5}`. `max(seq)=5`, nhưng seq 2 chưa được chứng minh. Không được chứng nhận prefix 5. Prefix liên tục từ baseline chỉ đến 1; cần điều tra khoảng hở và đối chiếu snapshot để biết thiếu D hay có lỗi bằng chứng.

Trong fixture, việc xác minh sequence đầy đủ và snapshot độc lập cùng được dùng. Sequence có đủ nhưng payload sai vẫn HOLD. Snapshot tình cờ giống hiện tại nhưng không có chứng cứ phạm vi/continuity cũng không đủ để suy một watermark phổ quát.

Với nguồn partitioned, không suy một thứ tự toàn cục từ các sequence cục bộ. Nếu mỗi partition có mốc riêng, lưu vector mốc hoặc kiểm soát tương đương. Chỉ quy về một mốc chung bảo thủ khi semantics và phạm vi cho phép; đừng lấy mốc lớn nhất của partition nhanh che partition chậm.

### 5.3 Nguồn không có thay đổi không đồng nghĩa pipeline sống

Sau Q1, giả sử nguồn không đổi tới 10:29:30. Lúc Qidle=10:30:00:

- MAX(lastChange) vẫn 10:08:00, tuổi 1320 giây.
- Nếu có bằng chứng nguồn được làm mới đến 10:29:30, continuity được xác minh và readback vẫn khớp, `W=10:29:30`, tuổi bao phủ 30 giây: PASS theo hợp đồng bài.
- Nếu chỉ thấy không có dòng mới mà không có bằng chứng nguồn/đường nạp, không thể biết nguồn thật yên hay pipeline đã dừng. Ghi UNKNOWN, không tự gia hạn W theo giờ máy.

Một heartbeat chỉ hữu ích nếu định nghĩa của nó chứng minh được điều đang cần: ví dụ nguồn đã được quan sát đến cutoff nào, đúng object và phạm vi nào. Một ping “service đang chạy” không chứng minh mọi chứng từ đã được bao phủ. Bài không yêu cầu tạo heartbeat trên SAP; chỉ yêu cầu không nhầm semantics của bằng chứng có sẵn.

## 6. Oracle JavaScript: tính lại và cố ý làm hỏng bằng chứng

Đoạn mã tự chứa sau dùng fixture trong bài. Mọi snapshot kỳ vọng được khai báo độc lập; không gọi mạng, không đọc/ghi file. Có thể đọc và tính trên giấy, hoặc chạy riêng trong một JavaScript runtime cục bộ được phép. Mã là công cụ dạy kiểm soát, không phải bộ điều khiển replication hay một implementation CDC cho SAP.

```javascript
(() => {
  'use strict';
  const assert = (ok, msg) => { if (!ok) throw new Error(msg); };
  const clone = x => JSON.parse(JSON.stringify(x));
  const T = x => `2026-12-17T${x}Z`;
  const keyFields = ['system','client','company','fiscalYear','document','item'];
  const payloadFields = ['currency','signedMinor','lastChange'];
  const doc = {A:'0000000101',B:'0000000102',C:'0000000103',
               D:'0000000104',E:'0000000105'};
  const row = (id, currency, signedMinor, hhmmss) => ({
    system:'S4_TRAIN',client:'100',company:'C100',fiscalYear:'2026',
    document:doc[id],item:'001',currency,signedMinor,lastChange:T(hhmmss)
  });
  const snapshots = {
    0:[row('A','VND',1000,'09:50:00'),row('B','VND',-200,'09:52:00'),
       row('C','USD',1250,'09:55:00')],
    3:[row('A','VND',1100,'10:00:00'),row('C','USD',1250,'09:55:00'),
       row('D','VND',2000,'10:02:00')],
    5:[row('A','VND',1100,'10:00:00'),row('C','USD',1300,'10:06:00'),
       row('D','VND',2000,'10:02:00'),row('E','VND',0,'10:08:00')]
  };
  // Actual readback is declared independently, not copied from expected.
  const read0 = [row('A','VND',1100,'10:00:00'),
                 row('C','USD',1250,'09:55:00'),
                 row('D','VND',2000,'10:02:00')];
  const read1 = [row('A','VND',1100,'10:00:00'),
                 row('C','USD',1300,'10:06:00'),
                 row('D','VND',2000,'10:02:00'),
                 row('E','VND',0,'10:08:00')];
  const explicitOffset = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:\d{2})$/;
  function instant(s) {
    assert(typeof s === 'string' && explicitOffset.test(s), 'TIMEZONE_REQUIRED');
    const ms = Date.parse(s);
    assert(Number.isFinite(ms), 'INVALID_INSTANT');
    return ms;
  }
  const sec = (later, earlier) => (instant(later)-instant(earlier))/1000;
  const k = r => JSON.stringify(keyFields.map(f => r[f]));
  function index(rows) {
    const m = new Map(); let duplicates = 0;
    for (const r of rows) {
      assert(keyFields.every(f => typeof r[f] === 'string' && r[f] !== ''), 'BAD_KEY');
      assert(r.system === 'S4_TRAIN' && r.client === '100' &&
             r.company === 'C100' && r.fiscalYear === '2026', 'OUTSIDE_SCOPE');
      assert(['VND','USD'].includes(r.currency), 'BAD_CURRENCY');
      assert(Number.isSafeInteger(r.signedMinor), 'BAD_MINOR_UNITS');
      instant(r.lastChange);
      if (m.has(k(r))) duplicates++;
      else m.set(k(r), r);
    }
    return {m,duplicates};
  }
  function compare(actual, expected) {
    const a = index(actual), e = index(expected);
    assert(e.duplicates === 0, 'BAD_EXPECTED_SNAPSHOT');
    const missing = [], extra = [], mismatch = [];
    for (const [key, r] of e.m) {
      if (!a.m.has(key)) missing.push(key);
      else if (payloadFields.some(f => a.m.get(key)[f] !== r[f])) mismatch.push(key);
    }
    for (const key of a.m.keys()) if (!e.m.has(key)) extra.push(key);
    return {missing,extra,mismatch,duplicates:a.duplicates,
      ok:!missing.length && !extra.length && !mismatch.length && a.duplicates===0};
  }
  function totals(rows) {
    index(rows);
    return rows.reduce((a,r) => {
      a[r.currency]=(a[r.currency] || 0)+r.signedMinor;
      assert(Number.isSafeInteger(a[r.currency]), 'TOTAL_OVERFLOW');
      return a;
    }, {});
  }
  function prefix(seqs) {
    assert(seqs.every(x => Number.isSafeInteger(x) && x > 0 && x <= 5), 'BAD_SEQUENCE');
    assert(new Set(seqs).size===seqs.length, 'DUPLICATE_EVIDENCE_SEQUENCE');
    const s = new Set(seqs); let p=0;
    while (s.has(p+1)) p++;
    return p;
  }
  const policy = {maxCoverageAge:180,maxSourceObservationAge:180};
  function evaluate(o) {
    if (!o.sourceCutoff || !o.coverageCutoff || !o.queryAt ||
        !o.continuityEvidence || !o.sourceObservationEvidence) {
      return {decision:'UNKNOWN_EVIDENCE'};
    }
    let q,s,w;
    try {q=instant(o.queryAt);s=instant(o.sourceCutoff);w=instant(o.coverageCutoff);}
    catch (_) {return {decision:'UNKNOWN_CLOCK'};}
    if (w>s || s>q) return {decision:'UNKNOWN_CLOCK'};
    if (!snapshots[o.certifiedSeq] || prefix(o.seenSeqs)!==o.certifiedSeq) {
      return {decision:'HOLD_CONTINUITY'};
    }
    const atCutoff=compare(o.actual,snapshots[o.certifiedSeq]);
    const versusSource=compare(o.actual,snapshots[5]);
    const coverageAgeSeconds=(q-w)/1000;
    const sourceObservationAgeSec=(q-s)/1000;
    const uncoveredSourceSpanSec=(s-w)/1000;
    assert(coverageAgeSeconds===sourceObservationAgeSec+uncoveredSourceSpanSec,'AGE_IDENTITY');
    let decision;
    if (!atCutoff.ok) decision='HOLD_INTEGRITY';
    else if (sourceObservationAgeSec>policy.maxSourceObservationAge) decision='UNKNOWN_SOURCE_OBSERVATION';
    else if (coverageAgeSeconds>policy.maxCoverageAge) decision='HOLD_STALE';
    else decision='PASS';
    return {decision,coverageAgeSeconds,sourceObservationAgeSec,
      uncoveredSourceSpanSec,atCutoff,versusSource,totals:totals(o.actual)};
  }
  const q0={queryAt:T('10:10:00'),sourceCutoff:T('10:08:00'),
    coverageCutoff:T('10:04:00'),certifiedSeq:3,seenSeqs:[1,2,3],actual:read0,
    continuityEvidence:'SYN_PREFIX_1_TO_3',sourceObservationEvidence:'SRC-MANIFEST-01'};
  const q1={queryAt:T('10:11:30'),sourceCutoff:T('10:11:00'),
    coverageCutoff:T('10:11:00'),certifiedSeq:5,seenSeqs:[1,2,3,4,5],actual:read1,
    continuityEvidence:'SYN_NO_CHANGE_THROUGH_101100',sourceObservationEvidence:'SRC-MANIFEST-02'};
  const r0=evaluate(q0),r1=evaluate(q1);
  assert(r0.decision==='HOLD_STALE' && r0.coverageAgeSeconds===360,'Q0_STALE');
  assert(r0.sourceObservationAgeSec===120 && r0.uncoveredSourceSpanSec===240,'Q0_AGES');
  assert(r0.atCutoff.ok && r0.versusSource.missing.length===1 &&
         r0.versusSource.mismatch.length===1,'Q0_DIFF');
  assert(r0.totals.VND===3100 && r0.totals.USD===1250,'Q0_TOTALS');
  assert(r1.decision==='PASS' && r1.coverageAgeSeconds===30 &&
         r1.versusSource.ok,'Q1_PASS');
  assert(r1.totals.VND===3100 && r1.totals.USD===1300,'Q1_TOTALS');
  // Independent negative cases: do not accumulate their mutations.
  const oldSource={...q1,sourceCutoff:T('10:08:00'),coverageCutoff:T('10:08:00')};
  assert(evaluate(oldSource).decision==='UNKNOWN_SOURCE_OBSERVATION','OLD_SOURCE');
  const gap={...q1,seenSeqs:[1,3,4,5]};
  assert(prefix(gap.seenSeqs)===1 && evaluate(gap).decision==='HOLD_CONTINUITY','GAP');
  const noZero=read1.filter(r => r.document!==doc.E);
  const dz=compare(noZero,snapshots[5]);
  assert(dz.missing.length===1 && totals(noZero).VND===3100,'ZERO_KEY_MISSING');
  assert(evaluate({...q1,actual:noZero}).decision==='HOLD_INTEGRITY','ZERO_HOLD');
  const wrongPayload=clone(read1); wrongPayload.find(r => r.document===doc.C).signedMinor=1400;
  assert(evaluate({...q1,actual:wrongPayload}).decision==='HOLD_INTEGRITY','PAYLOAD_HOLD');
  const duplicate=[...clone(read1),clone(read1[0])];
  assert(compare(duplicate,snapshots[5]).duplicates===1 &&
         evaluate({...q1,actual:duplicate}).decision==='HOLD_INTEGRITY','DUPLICATE_HOLD');
  assert(evaluate({...q1,sourceCutoff:null}).decision==='UNKNOWN_EVIDENCE','MISSING_IS_NOT_ZERO');
  assert(evaluate({...q1,sourceCutoff:T('10:12:00')}).decision==='UNKNOWN_CLOCK','FUTURE_CLOCK');
  assert(evaluate({...q1,queryAt:'2026-12-17T10:11:30'}).decision==='UNKNOWN_CLOCK','NO_ZONE');
  assert(instant('2026-12-17T17:11:30+07:00')===instant(T('10:11:30')),'UTC_EQUIVALENT');
  assert(sec('2026-12-18T00:01:00+07:00','2026-12-17T23:59:00+07:00')===120,'MIDNIGHT');
  const idle={...q1,queryAt:T('10:30:00'),sourceCutoff:T('10:29:30'),
    coverageCutoff:T('10:29:30'),continuityEvidence:'SYN_NO_CHANGE_THROUGH_102930',
    sourceObservationEvidence:'SRC-IDLE-03'};
  assert(evaluate(idle).decision==='PASS' && evaluate(idle).coverageAgeSeconds===30,'IDLE_PASS');
  const maxRowChange = Math.max(...read1.map(r => instant(r.lastChange)));
  assert((instant(idle.queryAt)-maxRowChange)/1000===1320,'MAX_ROW_NOT_COVERAGE');
  assert(evaluate({...idle,continuityEvidence:null}).decision==='UNKNOWN_EVIDENCE','IDLE_NOT_ASSUMED');
  const transport=sec(T('10:08:30'),T('10:08:00'));
  const bufferToMerge=sec(T('10:11:20'),T('10:08:30'));
  const mergeToRead=sec(q1.queryAt,T('10:11:20'));
  assert(transport===30 && bufferToMerge===170 && mergeToRead===10,'STAGE_DELAYS');
  assert(transport+bufferToMerge+mergeToRead===210,'OBSERVED_DELAY');
  console.log(JSON.stringify({
    Q0:{decision:r0.decision,coverageAgeSeconds:r0.coverageAgeSeconds,
      sourceObservationAgeSec:r0.sourceObservationAgeSec,
      uncoveredSourceSpanSec:r0.uncoveredSourceSpanSec,
      missingAtSourceCutoff:r0.versusSource.missing.length,
      mismatchAtSourceCutoff:r0.versusSource.mismatch.length,totals:r0.totals},
    Q1:{decision:r1.decision,coverageAgeSeconds:r1.coverageAgeSeconds,
      activeRows:read1.length,totals:r1.totals},
    e5:{transport,bufferToMerge,mergeToRead,observedReadDelay:210,
      firstVisibilityDelayLowerExclusive:120,firstVisibilityDelayUpperInclusive:210},
    idle:{coverageAgeSeconds:30,maxRowChangeAgeSeconds:1320},
    checks:'ALL_SYNTHETIC_ASSERTIONS_PASSED'
  },null,2));
})();
```

### 6.1 Đầu ra kỳ vọng

| Quan sát | Tuổi bao phủ | Tuổi chuẩn nguồn | Khoảng chưa bao phủ | Khóa active | Tổng VND / USD | Kết luận |
|---|---:|---:|---:|---:|---|---|
| Q0 | 360 s | 120 s | 240 s | 3 | 3100 / 1250 | HOLD_STALE |
| Q1 | 30 s | 30 s | 0 s | 4 | 3100 / 1300 | PASS fixture |
| Qidle với bằng chứng mới | 30 s | 30 s | 0 s | 4 | 3100 / 1300 | PASS fixture |

Ở Q0, so với chuẩn nguồn S0: thiếu một khóa E và sai payload một khóa C. So với snapshot prefix 3: khớp. Hai kết luận cùng đúng vì chúng trả lời hai mốc khác nhau.

Các ca âm độc lập chứng minh: thiếu E=0 vẫn bị bắt dù tổng VND không đổi; C sai số tiền bị bắt dù timestamp giữ nguyên; dòng A lặp bị bắt; sequence bị hở không được nâng watermark; thiếu chuẩn không thành 0; thời gian không có timezone hoặc ở tương lai không tạo PASS.

### 6.2 Giới hạn của oracle

- Các cờ `continuityEvidence` và `sourceObservationEvidence` chỉ là mã bằng chứng tổng hợp đã được tình huống giả định xác minh. Hàm không thẩm định được một log hay một cutoff từ SAP; không được thay chuỗi mã để tự tạo chứng nhận.
- Mối liên hệ giữa certifiedSeq và coverageCutoff do fixture quy định. Hàm không suy được cutoff thật từ MAX sequence, cũng không kiểm tự động semantics CDC của một connector.
- Parser yêu cầu offset rõ ràng cho tập timestamp ISO trong bài, không phải thư viện xác thực mọi định dạng ngày giờ. Dữ liệu thật cần validator, quy ước thời gian và kiểm chất lượng đầu vào phù hợp.
- Mã đối chiếu toàn bộ fixture nhỏ. Với dữ liệu lớn, thiết kế phép đọc phân vùng và bằng chứng đầy đủ tại nơi dữ liệu được quản lý; lấy mẫu không chứng minh không thiếu khóa.
- Không kiểm SAP runtime, transaction snapshot, mức cô lập truy vấn, quyền truy cập thực tế, cache SAC hay hiệu năng. Một dòng `ALL_SYNTHETIC_ASSERTIONS_PASSED` không phải PASS tenant.

## 7. Múi giờ, clock và tính nhất quán khi đo

### 7.1 Chuẩn hóa instant, giữ nguyên ngữ cảnh nghiệp vụ

`2026-12-17T17:11:30+07:00` và `2026-12-17T10:11:30Z` là cùng một instant. Đổi về UTC trước khi trừ; giữ chuỗi gốc, offset và nguồn timestamp trong bằng chứng để người khác đọc lại được.

Không trừ hai chuỗi hiển thị “17:11” và “10:11” thành 7 giờ nếu chưa xem timezone. Cũng không được tùy tiện nối `Z` vào chuỗi không có zone: thao tác đó gán nghĩa UTC chứ không chuyển từ múi giờ cũ sang UTC. Chuỗi `2026-12-17 10:11:30` cần chủ nguồn xác nhận timezone và semantics trước khi dùng.

Ngày nghiệp vụ vẫn có thể theo lịch địa phương. Một instant gần nửa đêm UTC có thể rơi vào ngày nghiệp vụ hôm sau tại UTC+7; điều đó không phải độ trễ. So sánh kỳ/posting date phải theo hợp đồng nghiệp vụ, còn độ trễ theo instant đã chuẩn hóa. Không đổi bộ lọc kỳ chỉ để làm các timestamp khớp.

### 7.2 Đồng hồ lệch và độ phân giải

Nếu timestamp nguồn đi trước đồng hồ quan sát 20 giây, phép trừ có thể âm. Chưa đủ cơ sở kết luận replication “nhanh hơn thời gian thực”. Ghi bất thường và xác minh đồng bộ đồng hồ, độ phân giải, nguồn tạo timestamp và timezone bằng quy trình được phép.

Nếu hợp đồng đo biết sai số đồng hồ tối đa, thể hiện thành khoảng độ trễ. Ví dụ độ trễ quan sát 170 giây với sai số tổng ±20 giây cho khoảng [150,190]. SLA 180 nằm trong khoảng đó, nên chưa thể chứng nhận chắc chắn đạt. Không chọn đầu dưới để PASS hoặc đầu trên để kết luận mọi dữ liệu chắc chắn chậm.

Sai số tổng ở đây là đầu vào đo lường được giả định, không phải sai số mặc định của SAP. Khi chưa có độ tin cậy của clock, đừng tạo một khoảng hẹp giả tạo.

### 7.3 Tránh chênh lệch do hai phép đọc không cùng mốc

Một query nguồn bắt đầu lúc 10:08 và kéo dài tới 10:12 không tự động là snapshot tại 10:08. Tương tự, hai bảng đọc lần lượt có thể thuộc hai trạng thái khác nhau. Cần biết cơ chế snapshot/cutoff có thể tái lập và ghi cả thời điểm query lẫn mốc dữ liệu được đọc.

Khi không có snapshot giao dịch xuyên object, đừng tuyên bố một mốc “as of” chung chỉ vì các query chạy gần nhau. Có thể ghi giới hạn từng object, cửa sổ kiểm tra, các thay đổi phát sinh trong cửa sổ và tác động tới kết luận; nếu hợp đồng đòi mốc nhất quán mà chưa có bằng chứng, giữ HOLD.

### 7.4 Nhiều object: mốc nhanh không che mốc chậm

Giả sử một báo cáo cần cả dòng chứng từ và bảng master bắt buộc, tại Q=10:11:30:

| Object bắt buộc | W đã chứng minh | Tuổi bao phủ |
|---|---|---:|
| Journal items | 10:11:00Z | 30 s |
| Master mapping | 10:05:00Z | 390 s |

Nếu cùng semantics cutoff và phạm vi, giới hạn bảo thủ cho báo cáo là mốc cũ hơn 10:05, tuổi 390 giây. Không lấy trung bình 210 giây, càng không lấy mốc journal 10:11 để ghi báo cáo đạt. Tuy vậy, lấy min cutoff chỉ cho giới hạn thời gian bảo thủ; **không tự chứng minh join nhất quán**. Vẫn kiểm khóa master thiếu, quan hệ nhiều-một, hiệu lực theo ngày và dữ liệu phù hợp với kỳ báo cáo.

Nếu master là snapshot được nghiệp vụ chấp nhận theo lịch khác, ghi rõ hợp đồng đó thay vì ép nó theo SLA journal. Nếu object bắt buộc chưa biết W, không bỏ nó khỏi mẫu số; kết luận báo cáo chưa xác định.

## 8. Sản phẩm mẫu: hồ sơ độ mới từ Q0 giữ lại đến Q1 đủ điều kiện

### 8.1 Kịch bản đầu-cuối và quyết định thiết kế

Nhóm kiểm soát báo cáo cần nhận bản sao SYN_JOURNAL_ITEM của C100/kỳ 2026-12, tại điểm consumer đã thống nhất, theo SLA 180 giây ở mục 1. Đầu vào cụ thể là baseline A–C, năm thay đổi của SRC-MANIFEST-01, hai readback Q0/Q1 và SRC-MANIFEST-02 xác nhận đoạn không thay đổi. Đây là tình huống **file space, Initial and Delta vào local table (file)** tổng hợp, không phải quan sát tenant.

Chuỗi đầu-cuối: chốt hợp đồng → chứng minh W0=10:04 từ prefix 1–3 và snapshot độc lập → ghi HOLD_STALE ở Q0 dù buffer đã nhận e4/e5 → nhận bộ bằng chứng merge/readback và chuẩn nguồn mới của tình huống → đối chiếu bốn khóa tại Q1 → ghi PASS fixture đến W1=10:11 trong một hồ sơ mới. Không tự thực hiện merge và không sửa kết luận lịch sử Q0. Sản phẩm bàn giao gồm bảng so Q0/Q1 ở mục 6.1, oracle có ca âm, hai biên bản ở mục 8.3 và ma trận ngoại lệ ở mục 8.4.

| Quyết định thiết kế | Vì sao chọn | Bằng chứng/ngoại lệ cần giữ |
|---|---|---|
| Đặt điểm đo tại tập consumer chỉ định | Buffer mới không đồng nghĩa tập báo cáo mới; tại Q0 phép đo 90 giây đang đo sai lớp | Q0 readback còn C=1250 và thiếu E dù e4/e5 đã nhận |
| Tách W, S và Q, không lấy MAX(lastChange) | Cùng dữ liệu đúng có thể có tuổi cutoff khác tuổi từng dòng; delete/no-change không được MAX mô tả đầy đủ | Q1 có W=S=10:11 và Q=10:11:30; MAX dòng vẫn 10:08 |
| Giữ snapshot chuẩn độc lập và đủ khóa/payload | Dòng E=0 bị mất không đổi tổng VND; sequence đủ cũng không chữa payload sai | So hai phía, kiểm duplicate và tính tổng riêng VND/USD trước khi nghiệm thu |
| Giữ bằng chứng theo lần quan sát và owner | Một kết quả tốt về sau không chứng minh lần trước đã đạt; thiếu quyền/clock không thể giải bằng đoán số | Hai mã hồ sơ Q0/Q1, điều kiện mở lại và giới hạn SAP runtime chưa kiểm |

**Nhánh ngoại lệ:** Nếu Q1 chỉ có readback mới nhưng vẫn dùng S0, tuổi chuẩn nguồn là 210 giây: UNKNOWN freshness, không PASS hiện tại. Nếu chuẩn mới có nhưng E bị thiếu, ghi HOLD_INTEGRITY dù VND=3100. Nếu không có no-change proof sau seq 5, không tự nâng W từ 10:08 lên 10:11 chỉ vì không thấy dòng mới. Các nhánh độc lập; không ghép chúng thành một sự cố tổng hợp không có trong dữ kiện.

### 8.2 Thu thập tối thiểu, không chạm vận hành

1. Chốt sản phẩm, consumer, grain, bộ lọc, SLA và owner nghiệm thu.
2. Xác nhận connection/object/load type/space type có đường nạp được hỗ trợ; nơi chưa biết ghi UNVERIFIED.
3. Ghi phiên bản cấu hình có hiệu lực và bằng chứng được phép xem, không lấy một bản thiết kế draft làm bằng chứng runtime.
4. Chọn cutoff nguồn có thể tái lập, ghi semantics và timestamp/offset; nếu không dựng lại được thì nêu giới hạn.
5. Đọc run details đúng flow/run/object/partition ở quyền được cấp. Ghi thời điểm quan sát để không biến ảnh monitor cũ thành trạng thái hiện tại.
6. Nếu là nhánh file-space của bài, tách bằng chứng buffer, merge và bảng; không dùng buffer update thay table readback.
7. Đối chiếu tập consumer với snapshot độc lập: đủ khóa, không trùng, payload, xóa, dòng 0, tổng theo currency.
8. Tính tuổi cutoff và độ mới chuẩn nguồn, ghi phần chưa bao phủ; quyết định PASS/HOLD/UNKNOWN theo hợp đồng.
9. Nếu dữ liệu qua persisted view hay lớp báo cáo riêng, kiểm điểm đó riêng và gắn cutoff được chứng minh. Không gọi PASS bảng là PASS toàn bộ SAC.
10. Lưu kết luận theo từng lần quan sát, owner xử lý và điều kiện kiểm lại. Không tự retry, merge, xóa buffer hay chỉnh interval chỉ để làm metric đẹp.

Quy trình này là thiết kế kiểm soát của bài, không phải một chuỗi thao tác đã chạy. Chỉ đọc dữ liệu và metadata cần thiết; không thu gom chứng từ cá nhân, token, mật khẩu hoặc log nhạy cảm vào biên bản. Khi cần hỗ trợ, chuyển vị trí bằng chứng được phép chia sẻ cho đúng người phụ trách, không sao chép toàn bộ dữ liệu ra ngoài phạm vi.

### 8.3 Hai biên bản theo từng lần quan sát

```text
Evidence scope: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Product: SYN_JOURNAL_ITEM consumer readback
Selection: system=S4_TRAIN; client=100; company=C100;
           fiscalYear=2026; business period=2026-12
Key: system+client+company+fiscalYear+document+item
Topology assumed: file space; Initial and Delta; local table (file)
Query instant Q0: 2026-12-17T10:10:00Z
Source observation: SRC-MANIFEST-01; seq 1..5;
                    cutoff S0=2026-12-17T10:08:00Z
Buffer observation: e4/e5 received at 2026-12-17T10:08:30Z
Certified visible scope: prefix 1..3; W0=2026-12-17T10:04:00Z
Readback: active 3; VND=3100; USD=1250 minor units
At W0: keys/payload match independent expected snapshot
Versus S0: missing E; mismatched C; duplicates=0
Coverage age / source-observation age / uncovered span: 360/120/240 seconds
Policy: coverage age<=180; source-observation age<=180; integrity required
Decision: HOLD_STALE for consumer freshness at Q0
Owner: file-table integration owner (role in synthetic scenario)
Next evidence: authorized merge observation + consumer readback;
               refreshed source cutoff and reconciliation
Not proven: SAP runtime, tenant permissions, source after S0, SAC cache
```

Biên bản Q1 là một bản ghi mới, liên kết Q0 nhưng không thay thế lịch sử:

```text
Evidence scope: SYNTHETIC / IN_MEMORY / NO_SAP_RUNTIME
Product: SYN_JOURNAL_ITEM consumer readback; same selection/key as Q0
Topology assumed: file space; Initial and Delta; local table (file)
Query instant Q1: 2026-12-17T10:11:30Z
Source observation: SRC-MANIFEST-02; seq 1..5 complete;
                    no further change through S1=2026-12-17T10:11:00Z
Merge evidence: synthetic task end at 2026-12-17T10:11:20Z
Certified visible cutoff W1: 2026-12-17T10:11:00Z
Readback: A=1100 VND; C=1300 USD; D=2000 VND; E=0 VND
Control: active rows=4; missing=0; extra=0; mismatch=0; duplicates=0
Totals: VND=3100; USD=1300 minor units
Coverage age / source-observation age / uncovered span: 30/30/0 seconds
Decision: PASS fixture at W1 only; Q0 remains HOLD_STALE
Owner: data-product acceptance owner (role in synthetic scenario)
Not proven: source after S1, SAP runtime, tenant rights, downstream SAC cache
```

Các tiêu chí chấp nhận của sản phẩm mẫu:

| Given — Dữ kiện | When — Phép kiểm | Then — Kết luận |
|---|---|---|
| Bộ bằng chứng Q0, SLA 180 giây | Readback đúng prefix 3, tuổi W0=360 và tuổi S0=120 | HOLD_STALE tại consumer; không dùng buffer 90 giây để PASS |
| Bộ bằng chứng Q1 gồm chuẩn nguồn mới và no-change proof | Readback bốn khóa khớp, các tuổi 30/30 và gap 0 | PASS fixture tại W1=10:11, không chứng nhận nguồn sau W1 |
| Chỉ bỏ E khỏi Q1 | Tổng VND vẫn 3100 nhưng missing=1 | HOLD_INTEGRITY; không chứng nhận W1 từ tập thiếu khóa |
| Chỉ dùng lại chuẩn S0 tại Q1 | Tuổi chuẩn nguồn 210 giây vượt 180 | UNKNOWN freshness dù readback có thể khớp snapshot S0 |

Người đọc cần thấy rõ dữ liệu nào đủ mới **ở thời điểm nào**. Phiếu mẫu không thay bằng chứng tenant thật và không cấp quyền cho consumer sử dụng dữ liệu chưa được nghiệm thu thực tế.

### 8.4 Ma trận quyết định khi gặp ngoại lệ

| Tình huống | Kết luận phù hợp | Hành động bằng chứng tiếp theo |
|---|---|---|
| Bảng đúng W nhưng W quá cũ | HOLD_STALE | Xác minh lớp chậm; giữ cutoff cuối đã chứng nhận |
| Chuẩn nguồn cũ hoặc không biết cutoff | UNKNOWN freshness | Làm mới bằng chứng nguồn qua người có quyền |
| Timestamp không có zone hoặc ở tương lai | UNKNOWN_CLOCK | Xác nhận semantics/clock; không ép giá trị về 0 |
| Đủ timestamp mới nhưng thiếu khóa hoặc sai payload | HOLD_INTEGRITY | Giữ danh sách lỗi và điều tra phạm vi dữ liệu |
| Buffer đã nhận, merge chưa được xác nhận | Chưa chứng minh consumer bắt kịp | Đọc bằng chứng merge/readback đúng nhánh file-space |
| Nguồn yên và có no-change proof mới | Có thể PASS nếu các cổng khác đạt | Ghi rõ cutoff và phạm vi được chứng minh |
| Nguồn yên nhưng chỉ biết service Active | UNKNOWN | Không gia hạn W bằng giờ máy hoặc status |
| Một object bắt buộc chưa có W | UNKNOWN ở mức sản phẩm | Giữ từng object riêng, yêu cầu bằng chứng phần thiếu |

Các nhãn quyết định là quy ước minh họa để làm rõ ý nghĩa. Một tình huống thật có thể vừa có lỗi integrity đã biết vừa thiếu chuẩn hiện tại; ghi cả hai phát hiện, không để một nhãn ưu tiên che phát hiện còn lại.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “90 giây, PASS” từ timestamp nhận buffer ở Q0 | Đo lớp vận chuyển thay vì query-visible; bỏ qua C cũ và E chưa hiện | Sai: Q0 trừ buffer. Đúng: chứng minh W từ consumer, tính 360/120/240 và giữ HOLD_STALE |
| Dùng MAX(lastChange) làm watermark đầy đủ | Một dòng mới che khoảng hở; delete không còn dòng và nguồn yên gây báo động giả | So prefix/continuity và snapshot độc lập; ghi riêng MAX dòng như thuộc tính chẩn đoán |
| Chỉ so tổng tiền hoặc loại dòng 0 trước kiểm | E mất nhưng VND không đổi; currency bị trộn sẽ che sai lệch USD | So đủ khóa/payload, count và duplicate trước tổng; giữ E và tách VND/USD |
| Gia hạn W bằng giờ máy khi nguồn yên | Không phân biệt nguồn thật không đổi với pipeline ngừng hoạt động | Yêu cầu source/no-change proof đúng phạm vi cùng readback; thiếu thì UNKNOWN, không tự đặt cutoff |
| Dùng chuẩn nguồn cũ để chứng nhận “hiện tại” | Q1 so S0 cũ 210 giây không đạt ngưỡng 180 dù snapshot có thể vẫn khớp | Ghi đúng kết luận khớp S0; làm mới bằng chứng nguồn trước kết luận freshness hiện tại |
| Nối Z hoặc ép độ trễ âm thành 0 | Gán sai timezone hay giấu clock skew tạo PASS giả | Xác nhận instant/offset và semantics; giữ UNKNOWN_CLOCK khi chưa giải thích được, không sửa timestamp nguồn |
| Cộng độ trễ từ các sự kiện khác nhau hoặc gọi 210 giây là lần đầu nhìn thấy chính xác | Polling chỉ giới hạn lần xuất hiện; ghép sự kiện làm sai tổng end-to-end | Dùng cùng e5 cho 30+170+10; báo lần quan sát dương 210 và khoảng lần đầu (120,210] giây |
| Lấy mốc journal nhanh nhất làm mốc toàn báo cáo | Master bắt buộc cũ hoặc join sai bị che, nhất là khi thiếu W | Giữ vector từng object; chỉ dùng min bảo thủ khi so sánh được và vẫn kiểm khóa/cardinality/hiệu lực |

## Bài thực hành

Các ca dưới đây độc lập; không cộng dồn lỗi giữa ca. Chỉ tính trên giấy hoặc xử lý fixture trong bộ nhớ.

### Bài 1. Sửa báo cáo “90 giây, PASS”

**Dữ kiện:** Q0=10:10:00Z; buffer nhận e4/e5=10:08:30Z; S0=10:08:00Z; W0=10:04:00Z. Ngưỡng hai loại tuổi đều 180 giây.

**Đầu ra:** Tính ba chỉ số cutoff; nêu 90 giây đo lớp nào; viết một câu quyết định có cutoff và điểm consumer.

### Bài 2. Timestamp mới nhưng thiếu dòng bằng 0

**Dữ kiện:** Lấy readback Q1 rồi chỉ bỏ E. Các dòng còn lại không đổi. Một người chỉ xem tổng VND và cho rằng dữ liệu vẫn đúng.

**Đầu ra:** Tính count và hai tổng theo currency; nêu cổng bắt được lỗi; có được dùng snapshot thiếu E để chứng nhận W1 không?

### Bài 3. Đọc lại sau một khoảng không thay đổi

**Dữ kiện:** Q=10:30:00Z; lastChange lớn nhất vẫn 10:08:00Z. Trường hợp A có bằng chứng nguồn mới và continuity đến 10:29:30Z, readback khớp. Trường hợp B chỉ có status Active từ màn hình, không có chuẩn nguồn mới.

**Đầu ra:** Tính tuổi MAX dòng và tuổi cutoff của A; quyết định A/B riêng; chỉ ra vì sao không được tự gán W cho B.

### Bài 4. Đổi múi giờ và xử lý phép đo chưa đủ chính xác

**Dữ kiện:** Q=`2026-12-17T17:11:30+07:00`, W=`2026-12-17T10:11:00Z`. Một phép đo sự kiện khác có độ trễ quan sát 170 giây, sai số tổng đã được xác minh ±20 giây, SLA=180.

**Đầu ra:** Đổi Q sang UTC, tính tuổi cutoff. Với phép đo riêng, nêu khoảng và kết luận có thể chứng nhận chắc chắn đạt hay chưa. Không trộn hai ca.

### Bài 5. Khoảng hở và sản phẩm nhiều object

**Dữ kiện:** Ca A chỉ có sự kiện `{1,3,4,5}` nhưng người vận hành ghi watermark 5. Ca B có journal W=10:11 và master bắt buộc W=10:05, Q=10:11:30; cả hai có semantics cutoff so sánh được, SLA chung=180 giây.

**Đầu ra:** Nêu prefix liên tục của A; tính giới hạn bảo thủ của B và cho biết min cutoff đã đủ chứng minh join đúng chưa.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Tuổi bao phủ=360, tuổi chuẩn nguồn=120, khoảng chưa bao phủ=240 giây. 90 là tuổi mốc nhận buffer, không phải độ trễ consumer. Kết luận: HOLD_STALE cho readback consumer tại Q0, mới chỉ chứng minh đến W0=10:04.
2. Còn 3 khóa, VND=3100, USD=1300; tổng giữ nguyên nhưng thiếu khóa E. Cổng tập khóa/raw count và đối chiếu snapshot bắt lỗi. Không chứng nhận W1 bằng readback thiếu E dù mọi số tiền cộng được vẫn khớp.
3. Tuổi MAX=1320 giây. A có tuổi cutoff=30, có thể PASS theo các giả định bằng chứng của bài. B là UNKNOWN; Active không chứng minh nguồn đã được quan sát đến mốc hiện tại.
4. Q=10:11:30Z, tuổi cutoff=30 giây. Ca sai số có khoảng [150,190] giây, vắt qua ngưỡng 180 nên chưa chứng nhận chắc chắn đạt; không phải kết luận chắc chắn vi phạm cho mọi khả năng.
5. Prefix liên tục A chỉ đến 1, không phải 5. Với B, mốc bảo thủ 10:05, tuổi=390 giây, HOLD theo SLA chung. Min cutoff không chứng minh join đúng; còn phải kiểm khóa master, cardinality và hiệu lực nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời trước khi mở gợi ý. Các câu này kiểm cách diễn giải, không thay cho phép tính của phần thực hành.

1. Một bảng khớp snapshot tại W có đủ để kết luận báo cáo đủ mới tại Q không? Hai cổng nào còn phải xét?
2. Vì sao Delta Completed At và Delta Records Count không tự chứng minh cutoff commit nguồn đã được phản ánh đầy đủ?
3. Ở topology nào bài này mới xét inbound buffer và merge? Có được áp tên metric đó cho mọi bảng HANA standard-space không?
4. Readback có đủ prefix sự kiện nhưng C mang số tiền sai. Có được nâng cutoff chỉ dựa trên continuity không? Vì sao?
5. W lớn hơn S hoặc timestamp nguồn ở tương lai so với Q phải được xử lý thế nào? Có nên chặn giá trị âm thành 0 không?
6. Nếu hai phép đọc consumer chỉ cho biết E vắng rồi hiện, biết thêm merge end có đủ để khẳng định chính xác giây đầu E nhìn thấy ở toàn bộ báo cáo không?
7. Tại sao một PASS cho local table không tự là PASS cho persisted view hoặc báo cáo SAC đọc phía sau? Biên bản cần nêu ranh giới gì?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

**Câu 1.** Chưa. Phải xét tuổi W tại Q theo SLA và độ mới/semantics của chuẩn nguồn S, cùng phạm vi consumer; dữ liệu đúng tại mốc cũ vẫn có thể stale. Nếu hợp đồng yêu cầu parity ở cutoff mới nhất, còn phải đáp ứng cổng đó thay vì tự áp bounded-lag.

**Câu 2.** Chúng mô tả vận hành lần delta và số operation theo định nghĩa sản phẩm, không phải bằng chứng mọi khóa/payload đã được consumer đọc tại một cutoff nguồn. Phải nối đúng run/object, bằng chứng nguồn/continuity và readback; metric trống không được coi là 0.

**Câu 3.** Nhánh minh họa là replication flow tạo trong file space, Initial and Delta, đích local table (file). Không tổng quát sang standard-space/HANA; ở đường khác phải xác minh các lớp thực tồn tại và điểm consumer thay vì tự gán buffer/merge.

**Câu 4.** Không. Continuity chỉ là một lớp bằng chứng của fixture; snapshot độc lập còn phải khớp khóa/payload. C sai amount là HOLD_INTEGRITY, dù sequence và tổng số dòng có vẻ đúng; không nâng W bằng một cổng đạt để che cổng thất bại.

**Câu 5.** Ghi bất thường về semantics/phạm vi/clock và giữ UNKNOWN_CLOCK cho kết luận thời gian tới khi xác minh được. Ép về 0 giấu nguyên nhân và tạo PASS giả; phải giữ timestamp/offset gốc trong bằng chứng được phép.

**Câu 6.** Không. Hai lần đọc chỉ khoanh khoảng xuất hiện tại điểm truy vấn đã nêu; merge end không tự chứng minh mọi view/cache đã nhìn thấy dữ liệu ngay lúc đó. Giữ khoảng lần đầu (10:10:00,10:11:30] của fixture và đo riêng lớp consumer cuối nếu cần.

**Câu 7.** Các lớp phía sau có thể có chu kỳ persistence hoặc cache riêng. Biên bản phải chỉ rõ bảng/view và điểm readback, cutoff/phạm vi đã chứng minh, điểm downstream chưa quan sát; không đổi PASS bảng thành lời bảo đảm SAC hiện tại.

</details>

## Checklist nghiệm thu

- [ ] Chốt đúng sản phẩm, điểm consumer, grain, khóa, phạm vi company/kỳ và SLA; ngưỡng 180 giây được nhận diện là giả định bài.
- [ ] Xác minh topology, load type và capability đúng nguồn/object/đích; chỉ xét buffer/merge với nhánh file-space phù hợp.
- [ ] Giữ Q, S, W cùng semantics/instant và nguồn bằng chứng; không dùng posting date hoặc MAX dòng để thay cutoff.
- [ ] Bằng chứng nguồn còn mới và có thể tái lập; chuẩn thiếu/cũ được ghi UNKNOWN thay vì 0.
- [ ] Prefix/continuity được kiểm theo phạm vi thực tế; không lấy max sequence hoặc partition nhanh để che khoảng hở.
- [ ] Readback được so snapshot độc lập đủ khóa/payload, xóa và dòng 0; không thiếu/thừa/lặp và tổng tách currency.
- [ ] Tính riêng tuổi W, tuổi S, khoảng S-W và kiểm đẳng thức khi các mốc hợp lệ; không gán đó thành độ trễ mọi sự kiện.
- [ ] Timestamp có offset rõ; trường hợp tương lai, clock uncertainty hoặc ngưỡng nằm trong khoảng sai số chưa được chứng nhận chắc chắn đạt.
- [ ] Phân biệt lần quan sát dương với thời điểm đầu nhìn thấy; không ghép thành phần trễ của các sự kiện khác nhau.
- [ ] Nguồn yên chỉ được gia hạn cutoff bằng no-change proof/continuity/readback phù hợp; status Active chưa đủ.
- [ ] Sản phẩm nhiều object và các lớp persisted/report có ranh giới kiểm riêng; min cutoff không thay chứng minh join nhất quán.
- [ ] Lưu riêng Q0/Q1, owner và điều kiện kiểm lại; không lộ bí mật/dữ liệu thật, không tự retry/merge/configure, không tuyên bố đã kiểm SAP runtime.

## 9. Ghi nhớ trước khi ký biên bản

- Ghi đúng điểm dữ liệu được tiêu thụ, không nhầm source, buffer, bảng và báo cáo.
- Ghi cutoff, phạm vi, semantics timestamp và timezone, không chỉ ghi giờ mở monitor.
- Tách tuổi mốc bao phủ, tuổi chuẩn nguồn, khoảng chưa bao phủ và độ trễ từng sự kiện.
- MAX(lastChange) không chứng minh prefix đầy đủ; delete và no-change là hai phản ví dụ quan trọng.
- Dòng bằng 0, currency và payload phải được kiểm, dù tổng tiền không đổi.
- Readback đúng mốc cũ chưa đủ mới; timestamp mới chưa chắc dữ liệu đúng.
- Nguồn yên chỉ cho phép gia hạn cutoff khi có bằng chứng phù hợp, không theo phỏng đoán.
- Bằng chứng thiếu là UNKNOWN, thời gian âm là dấu hiệu cần điều tra, không phải PASS=0.
- Với file-space Initial and Delta, kiểm buffer và merge riêng; không suy rộng sang mọi target.
- PASS trong bài chỉ dành cho fixture. Muốn chứng nhận SAP hoặc SAC thật phải có quan sát và bằng chứng đúng môi trường được cấp quyền.

## Tài liệu tham khảo

Các nguồn SAP chính thức dưới đây được mở và đối chiếu ngày **17/12/2026**. Nhãn nút và khả năng hỗ trợ có thể thay đổi theo release, loại space, connection và object; kiểm tài liệu phù hợp môi trường trước khi áp dụng thật. Fixture, công thức kiểm soát, ngưỡng 180 giây và các nhãn quyết định là thiết kế học tập của bài, không phải một SLA hay cơ chế watermark mặc định của SAP.

1. [Understanding Replication Flow Metrics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/understanding-replication-flow-metrics-39c116d.md): ý nghĩa metric delta và ngữ cảnh object/partition.
2. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): status, run details và việc quan sát trạng thái đúng lần chạy.
3. [Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): delta interval và chế độ theo lịch; không đồng nhất lịch với SLA end-to-end.
4. [Creating a Replication Flow — Merge Data Automatically](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md?plain=1#L1623-L1635): điều kiện file-space, Initial and Delta và việc dữ liệu chờ merge.
5. [Monitoring Local Tables (File)](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-local-tables-file-6b2d007.md): tách cập nhật bảng và các chỉ báo buffer/merge.
6. [Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md): xác minh load type được hỗ trợ ở cả hai đầu.
