# Đối chiếu story SAC với báo cáo S/4HANA theo cùng kỳ, tiền tệ, trạng thái chứng từ và phạm vi tổ chức

> **Chương:** Phân tích và kế hoạch  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Tình huống thực hành:** **DT-06 · Tổng doanh thu khớp nhưng sai theo từng công ty**, nhánh **doanh-thu**.

## 1. Vì sao tổng trên SAC khớp vẫn có thể là báo cáo sai?

**SAP Analytics Cloud (SAC)** có thể trình bày một *story* gồm biểu đồ, bảng, bộ lọc và phép tính lấy dữ liệu từ mô hình phân tích. Một story hiển thị **120 triệu đồng** và báo cáo SAP S/4HANA cũng hiển thị **120 triệu đồng** chưa đủ chứng minh hai hệ thống có cùng dữ liệu đúng. Tổng có thể khớp do **hai sai lệch trái dấu bù nhau**, hoặc do một công ty bị thiếu dữ liệu trong khi công ty khác thừa dữ liệu.

Khi đối chiếu doanh thu, phải kiểm tra tối thiểu **cùng kỳ**, **cùng tiền tệ**, **cùng trạng thái chứng từ**, **cùng phạm vi tổ chức** và **cùng công thức chỉ tiêu**. Sau đó kiểm tiếp **số dòng, khóa chứng từ, dữ liệu chi tiết, phiên bản dữ liệu và quyền người dùng**.

Sau bài này, người học có thể:

1. Thiết lập một **hợp đồng đối chiếu** giữa báo cáo nguồn S/4HANA và story SAC để không so hai tập dữ liệu khác định nghĩa.
2. Xác minh **số ròng có dấu**, bản gốc và bản đảo, khóa dữ liệu, chứng từ đã ghi sổ và thời điểm dữ liệu được nạp.
3. Truy sai lệch qua các lớp **chứng từ FI → truy vấn/CDS được phép dùng → pipeline nạp → mô hình SAC → story, bộ lọc và quyền truy cập**.
4. Phân tích tình huống **DT-06**: tổng nguồn bằng tổng SAC nhưng doanh thu công ty A và B đều sai trước sửa.
5. Đề xuất nạp bù an toàn theo nhật ký L1/L2/L3, kiểm **idempotency**, không nhân đôi bản đảo khi join và chỉ công bố lại sau khi mọi checkpoint đạt.
6. Kiểm nghiệm thu bằng các vai trò **U-A, U-B, U-AB, U-0**, cả trên biểu đồ, chi tiết, bộ lọc và tệp xuất.

**Phân biệt:** so khớp về **số học** (*numerical reconciliation*) và so khớp về **dữ liệu, nguồn gốc và quyền truy cập** (*data lineage and access validation*) là các mức kiểm tra khác nhau. Một tổng bằng nhau chỉ chứng minh một phương trình tổng, không chứng minh từng công ty hoặc từng dòng chứng từ đúng.

Các mã và số liệu của DT-06 do tình huống thực hành cung cấp, không phải dữ liệu production được truy vấn từ SAP. Cách đặt tên trường, giao diện Fiori, CDS, kết nối live/import và cơ chế delta phải được xác minh theo landscape triển khai.

## 2. Hiểu đường đi từ S/4HANA đến story SAC

### 2.1. Năm lớp cần kiểm chứng

~~~mermaid
flowchart LR
    A[S/4HANA: chứng từ đã ghi sổ và ledger 0L] --> B[Truy vấn hoặc CDS được phép dùng]
    B --> C[Trích xuất / delta / kết nối]
    C --> D[Mô hình SAC: dimensions và measures]
    D --> E[Story SAC: filters, widgets và exports]
    E --> F[Người dùng theo quyền]
~~~

| Lớp | Điểm cần kiểm chứng | Sai lệch có thể phát sinh |
|---|---|---|
| **1. Chứng từ nguồn** | Company code, ledger, fiscal year, posting date, trạng thái ghi sổ, amount có dấu, bản đảo và reference | So sai kỳ, sai công ty, bỏ bản đảo hoặc lấy dữ liệu chưa post |
| **2. Truy vấn nguồn** | Nguồn CDS/analytical query được phê duyệt, parameter, filter, aggregation, authorization | Nguồn truy vấn loại dấu âm hoặc lấy khác phạm vi báo cáo chuẩn |
| **3. Nạp/kết nối** | Chế độ import/live, incremental delta, checkpoint, lần chạy, trạng thái job, bản ghi bị reject | Thiếu lượt nạp, mốc cập nhật sai, tải lặp hoặc dữ liệu cũ |
| **4. Mô hình SAC** | Key, mapping dimension, measure có dấu, calculated/restricted measure, model filter, join cardinality | Đảo dấu, duplicate dòng, sai company mapping hoặc tính lại tổng |
| **5. Story và quyền** | Page/story/widget filters, input controls, drill-down, security role, data access và export | Người dùng nhìn thấy số khác nhau; chi tiết bị lộ hoặc bộ lọc làm mất dữ liệu |

Nếu story lấy dữ liệu **live**, phần kiểm nạp có thể được thay bằng kiểm **kết nối, truy vấn và cache theo giải pháp thực tế**; không áp cơ chế incremental import cho mọi kết nối live. **DT-06 có nhật ký ba lượt L1/L2/L3**, vì vậy bài tập tập trung vào luồng đã có bước nạp/đồng bộ ở đích.

### 2.2. Không phải mọi báo cáo S/4HANA đều là một chuẩn nguồn

Trong dự án thực tế có thể tồn tại:

- Báo cáo G/L theo **ledger và posting date**, dựa trên chứng từ kế toán đã ghi sổ.
- Báo cáo billing SD theo **billing date** và trạng thái hóa đơn; có thể khác kỳ hoặc chưa chuyển FI.
- CDS view/analytical query được chuẩn hóa cho chỉ tiêu doanh thu, có logic lọc và kiểm soát quyền riêng.
- Story SAC dùng mô hình import hoặc live, có measure đã biến đổi so với amount gốc.

Phải có **chủ nghiệp vụ phê duyệt định nghĩa chỉ tiêu** và xác định **nguồn đối soát được phép dùng**, không tùy chọn báo cáo cho ra con số “đẹp”. Với DT-06, nguồn kiểm soát đã được xác định: **dòng doanh thu đã ghi sổ ở ledger 0L theo ngày hạch toán**, không thay bằng kỳ hóa đơn hoặc một chỉ tiêu doanh thu khác.

## 3. Hợp đồng đối chiếu: khóa phạm vi trước khi so

| Chiều | Câu hỏi cần chốt | Giá trị bắt buộc của DT-06 |
|---|---|---|
| **Kỳ và ngày** | Theo posting date, document date hay billing date? | **06/2026**, theo **ngày hạch toán (posting date)** |
| **Sổ kế toán** | Ledger nào? | **0L** |
| **Thời điểm dữ liệu** | Mốc dữ liệu nguồn/đích, timezone và lần đồng bộ cuối? | **18:00 ngày 30/06**, **múi giờ Việt Nam** |
| **Tiền tệ và đơn vị** | Local/group/transaction currency, scale và tỷ giá? | **VND**, đơn vị **triệu đồng**, **không chuyển đổi tỷ giá** |
| **Trạng thái chứng từ** | Posted, parked, reversed hay cancelled? | **Tất cả bốn dòng đã ghi sổ**; giá trị đảo là **dòng có dấu âm đã ghi sổ** |
| **Phạm vi tổ chức** | Company code, plant, sales organization...? | **Công ty A và B**, kiểm từng công ty và tổng A+B |
| **Công thức đo** | Giá trị gộp hay ròng, xử lý đảo và dấu ra sao? | **Tổng giá trị có dấu của các dòng doanh thu**, không loại bản gốc hoặc dòng âm |
| **Khóa và hệ thống** | Key nào để tái lập dữ liệu và tránh duplicate? | **S1 + company code + fiscal year 2026 + document number + line item** |

**Định nghĩa chỉ tiêu trong ca thực hành:**

\[
\text{Doanh thu ròng theo công ty} =
\sum_{\substack{\text{dòng đã ghi sổ thuộc công ty}\\
\text{posting date trong 06/2026, ledger 0L}\\
\text{nằm trong snapshot 18:00}}}
\text{Giá trị doanh thu có dấu}
\]

**Không** dùng số tiền tuyệt đối, không lấy “dòng mới nhất” theo tham chiếu hóa đơn, không xóa riêng hóa đơn gốc khi có bản đảo. Số âm **đã nằm trong giá trị chứng từ đảo**; không đảo dấu thêm lần nữa.

### 3.1. Kỳ hạch toán và mốc dữ liệu là hai chiều khác nhau

- **Kỳ kế toán:** lấy dòng có posting date thuộc **tháng 06/2026** ở ledger 0L.
- **Snapshot đồng bộ:** các dòng trong phạm vi nguồn đã được ghi sổ **đến 18:00 ngày 30/06**, theo múi giờ Việt Nam.

Dòng B ghi sổ lúc **17:50** vẫn thuộc kỳ 06/2026 và phải có trong snapshot 18:00, dù pipeline đồng bộ bị dừng trước đó. Thiếu dòng này là **lỗi đồng bộ**, không phải lý do đổi posting date hoặc chuyển kỳ.

L1/L2/L3 là **nhật ký thử**; trong SAP thật, delta có thể dựa trên change timestamp, offset, khóa hoặc cơ chế được nguồn hỗ trợ chứ không nhất thiết là trường giờ ghi sổ.

### 3.2. Trạng thái đã ghi sổ và bản đảo

Trong DT-06, **cả bốn dòng đã ghi sổ**. Dòng **“Đảo INV-A”** không phải hóa đơn đang chờ duyệt hoặc tài liệu chưa post. Nó có giá trị **−120 triệu đồng**, bù với dòng gốc **+120** của cùng công ty A về mặt chỉ tiêu. Nếu loại giá trị âm, hệ thống sẽ làm **phình doanh thu A**.

Đối với bài tập này, kế toán nghiệp vụ đã định nghĩa **cộng cả gốc và đảo với dấu hiện có**. Nghiệp vụ khác có thể có quy tắc cancellation hoặc revenue recognition riêng, nhưng không được áp quy tắc đó để tự thay đổi công thức DT-06.

## 4. Đề thực hành DT-06: tổng đúng nhưng công ty sai

### 4.1. Dữ liệu nguồn chuẩn tại 18:00

| Công ty | Chứng từ/dòng, hệ thống S1, năm 2026 | Giờ ghi sổ 30/06 | Tham chiếu | Giá trị (triệu VND) | Lượt |
|---|---|---|---|---:|---|
| **A** | **61001/10** | **16:20** | **INV-A** | **+120** | **L1** |
| **A** | **61002/10** | **17:15** | **Đảo INV-A** | **−120** | **L2** |
| **B** | **62001/10** | **17:40** | **INV-B** | **+75** | **L3** |
| **B** | **62002/10** | **17:50** | **INV-B2** | **+45** | **L3** |

*Khóa đầy đủ* của dòng đầu là **(S1, A, 2026, 61001, 10)**. Các dòng còn lại cũng phải giữ **S1, company code và fiscal year** bên cạnh số chứng từ và dòng. Không coi riêng **61001/10** là khóa đủ an toàn trong hệ thống có nhiều công ty hoặc nguồn.

**Nhật ký thử và sự cố trước sửa:**

| Lượt | Cửa sổ giờ | Điều phải có | Trạng thái trước sửa |
|---|---|---|---|
| **L1** | Đến hết **17:00** | Dòng A **+120** lúc 16:20 | **Đã nạp** |
| **L2** | Sau **17:00** đến hết **17:30** | Dòng đảo A **−120** lúc 17:15 | **Bị loại nhầm bởi filter dấu âm** |
| **L3** | Sau **17:30** đến hết **18:00** | Hai dòng B **+75**, **+45** | **Chưa chạy do tác vụ dừng** |

**Đích SAC trước sửa chỉ có dòng 61001/10**. Không suy diễn thêm dòng ẩn nào khác: trạng thái này đã được chốt trong DT-06.

### 4.2. Yêu cầu người học

1. Lập bảng so **từng company code và tổng**, hiển thị **đích − nguồn**, đồng thời ghi số dòng.
2. Chỉ ra **hai nguyên nhân độc lập** làm tổng trước sửa khớp nhưng kết quả theo công ty sai.
3. Thiết kế nạp bù **đúng ba full keys**, không nhân lại dòng L1; sửa filter âm và xử lý L2/L3 theo cơ chế được nguồn hỗ trợ.
4. Kiểm trạng thái sau L2 và L3; giải thích vì sao **chưa thể công bố sau L2**.
5. Chứng minh retry cùng phạm vi **không tạo duplicate**, không join bản đảo làm nhân số dòng.
6. Kiểm bốn vai trò **U-A/U-B/U-AB/U-0** trên story, drill-down, filter, export và kết nối thực tế.
7. Lập evidence release với nguồn, rule, count, log từng lượt, thời điểm và người ký.

**Hãy tự giải trước khi xem lời giải tại mục 7 và mục 14.** Các mục tiếp theo hướng dẫn quy trình và cách nghiệm thu dựa trên dữ liệu gốc DT-06.

## 5. Truy ngược từ story về chứng từ SAP

### Bước 1 — Chốt cùng một phiên đối chiếu

Ghi kỳ **06/2026**, ledger **0L**, company **A+B**, VND/triệu đồng, status **posted**, thước đo **SUM(amount có dấu)**, mốc **18:00 ngày 30/06 giờ Việt Nam**, system **S1**. Từ đó xác định truy vấn S/4HANA đã được phép dùng và bản dữ liệu SAC phù hợp.

Ghi mọi bộ lọc ở cả hai phía: page filters, story filters, widget filters, model filters, restricted measures và điều kiện ngầm theo người dùng. Nếu S/4 đang lấy A+B mà widget SAC chỉ lấy A, hai tập không thể so trực tiếp.

### Bước 2 — Đọc nguồn ở cấp chi tiết và tổng

Truy vấn nguồn **theo full key** rồi tổng hợp **theo company code**. Dữ liệu phải chứng minh cả dòng **61001/10** và dòng đảo **61002/10** đã post, cùng hai dòng B trước mốc 18:00.

Ngoài số ròng, xuất **row count, tổng các giá trị dương và tổng các giá trị âm**. Khi có bản đảo, tổng 0 vẫn có thể đến từ hai dòng nghiệp vụ thực, nên không thể chỉ nhìn số ròng.

### Bước 3 — Từ story SAC mở ngược qua model

1. Ghi tên story, page, widget, model/connection, thời điểm truy vấn, user và cách làm mới dữ liệu.
2. Kiểm measure doanh thu là **SUM signed amount** hay calculated/restricted measure với filter khác.
3. Kiểm company dimension map đúng **A/B** và filter đang lấy công ty nào.
4. Kiểm dimension thời gian đang dùng **posting date 06/2026**; không nhầm document date, billing date, load date.
5. Kiểm currency/scale: **VND/triệu đồng**, không chia lại một triệu hoặc áp FX vô lý.
6. Drill xuống document/item và so full key, amount, sign và reference.

Một ô **total 120** không đủ: nguồn A0/B120, đích trước sửa A120/B0 vẫn cho cùng total.

### Bước 4 — Xác định tầng đầu tiên có sai

~~~mermaid
flowchart TD
    A[Chốt 0L, 06/2026, VND, A+B, posted, 18:00] --> B[Truy nguồn S/4HANA theo khóa và company]
    B --> C[Kiểm CDS/query và bộ lọc có dấu]
    C --> D[Kiểm nhật ký nạp L1 L2 L3]
    D --> E[Kiểm model SAC: key, measure, mapping, join]
    E --> F[Kiểm story: filters, drill, export]
    F --> G{Đủ từng khóa và từng company?}
    G -- Không --> H[Xác định lỗi đầu tiên và sửa đúng nguyên nhân]
    H --> D
    G -- Có --> I[Kiểm quyền bằng user thật]
    I --> J{Quyền và toàn bộ gate PASS?}
    J -- Không --> K[Ghi ngoại lệ, chưa công bố]
    J -- Có --> L[Business sign-off và publish]
~~~

Nếu nguồn đủ bốn khóa nhưng sau nạp chỉ có một, **không sửa biểu đồ** để bù số; lỗi nằm trước hoặc ở lớp nạp/model. Nếu model đủ bốn khóa nhưng story loại âm, kiểm model/story. Nếu các user thấy số khác nhau, phải điều tra thêm **data access/authorization**, không tự kết luận thiếu dữ liệu.

## 6. Chẩn đoán từng lượt L1/L2/L3

### 6.1. L1 — khóa đã có, không nạp lại

L1 chốt đến **17:00**, đã nạp **(S1, A, 2026, 61001, 10)** với **+120**. Trước sửa đây là **khóa duy nhất** ở đích. Khi khôi phục pipeline, không tạo lần thứ hai dòng này.

Lưu log L1, mốc giờ, row count, target key, amount và phiên bản rule. Nếu chạy lại bằng append không kiểm key, hai bản +120 sẽ làm A tăng giả lên **+240**; đó là **duplicate import**, không phải lỗi chứng từ FI.

### 6.2. L2 — filter âm làm mất dòng đảo

Trong khoảng **(17:00, 17:30]**, nguồn có **(S1, A, 2026, 61002, 10)** lúc 17:15 với **−120**. Nó đã post, thuộc ledger 0L/kỳ 06/2026, là thành phần bắt buộc của measure có dấu.

L2 bị **quy tắc lọc sai dấu âm** loại khỏi dữ liệu. Không sửa amount từ −120 thành +120 hoặc đổi phép cộng thành tổng trị tuyệt đối; phải **loại điều kiện lọc sai, bảo toàn dấu và replay L2** có đối chiếu.

Sau L2, A có +120 và −120, tổng A = **0**. Nhưng L3 chưa nạp nên đây chỉ là **trạng thái trung gian**.

### 6.3. L3 — job dừng trước cửa sổ cuối

Trong khoảng **(17:30, 18:00]**, hai dòng B đã post:

- **(S1, B, 2026, 62001, 10)** lúc **17:40**, **+75** triệu.
- **(S1, B, 2026, 62002, 10)** lúc **17:50**, **+45** triệu.

L3 **bị bỏ qua do tác vụ dừng**; không có nghĩa công ty B không phát sinh doanh thu. Phục hồi L3 theo cơ chế delta/recovery được nguồn hỗ trợ; bảo đảm checkpoint không nhảy vượt qua mốc đã xác nhận trước khi **hai khóa B** thực sự có tại target và được đối chiếu.

**Hai lỗi phải sửa đồng thời:** L2 loại nhầm dòng âm, L3 không chạy. Chỉ khắc phục một trong hai vẫn không hoàn thành đối soát.

### 6.4. Biên thời gian và watermark

~~~text
L1: t <= 17:00
L2: 17:00 < t <= 17:30
L3: 17:30 < t <= 18:00

t = thời điểm ghi sổ ngày 30/06/2026, theo giờ Việt Nam.
Đây là quy ước nhật ký thử DT-06, không phải đặc tả CDC của SAP.
~~~

Trong vận hành thật, watermark/delta có thể dựa trên change timestamp, sequence/offset hoặc cơ chế extract riêng. Nếu nguồn cho phép **overlap/replay**, xử lý lại có thể đọc dòng cũ; điều kiện bắt buộc là **idempotent merge theo full key**. Không xem “job chạy xong” là bằng chứng dữ liệu đã đủ.

## 7. Tự đối chiếu kết quả số học và trạng thái sau sửa

### 7.1. Nguồn S/4HANA và đích trước sửa

**Nguồn tại 18:00:**

- **A:** +120 − 120 = **0** triệu đồng, **2 dòng**.
- **B:** +75 + 45 = **120** triệu đồng, **2 dòng**.
- **Tổng:** 0 + 120 = **120** triệu đồng, **4 dòng**.

**Đích trước sửa:** chỉ có dòng **A +120**, nên A = **120**, B = **0**, tổng = **120** triệu đồng và **1 dòng**.

| Phạm vi | Dòng nguồn | Nguồn (triệu VND) | Đích trước sửa | **Đích − Nguồn** | Đích đúng sau bù |
|---|---:|---:|---:|---:|---:|
| **A** | **2** | **0** | **120** | **+120** | **0** |
| **B** | **2** | **120** | **0** | **−120** | **120** |
| **Tổng A+B** | **4** | **120** | **120** | **0** | **120** |

**Cạm bẫy:** dòng tổng có **đích − nguồn = 0**, nhưng **cả hai công ty sai 120 triệu theo hai chiều ngược nhau**. Ghi “TOTAL PASS” khi chưa so công ty và document keys là nghiệm thu sai.

### 7.2. Ba mốc kết quả và quyết định công bố

| Mốc | Khóa ở đích | Dòng | Tổng dương | Tổng âm | A | B | Ròng | Công bố? |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **Trước sửa: chỉ L1** | 61001/10 | **1** | **+120** | **0** | **120** | **0** | **120** | **Không** |
| **Đã khôi phục L2** | 61001/10; 61002/10 | **2** | **+120** | **−120** | **0** | **0** | **0** | **Không** |
| **Đã khôi phục L3** | 61001/10; 61002/10; 62001/10; 62002/10 | **4** | **+240** | **−120** | **0** | **120** | **120** | **Chỉ sau khi mọi gate và quyền PASS** |

Các số tiền trong bảng tính bằng **triệu VND**. Có **đúng ba dòng thiếu cần nạp bù**: một dòng **−120** của L2, hai dòng **+75, +45** của L3. Không append lại dòng +120 của L1.

**Vì sao sau L2 không thể công bố?** Tổng đích = **0**, tổng nguồn tại 18:00 = **120**. Dù A đã đúng, B thiếu **cả hai dòng**, nên snapshot chưa đủ.

### 7.3. Bất biến khi chạy lại

~~~text
Full keys riêng biệt:         4
Số dòng thực ở target:        4
Positive signed amount:     +240 triệu VND
Negative signed amount:     -120 triệu VND
Net revenue:                 120 triệu VND
Company A:                     0 triệu VND; 2 dòng
Company B:                   120 triệu VND; 2 dòng
Duplicate full keys:           0
~~~

Chạy lại cùng phạm vi, cùng dữ liệu nguồn phải giữ nguyên **4 khóa, từng số dư và các tổng theo dấu**. Nếu row count tăng lên 5 hoặc tổng dương tăng lên 360 do append trùng L1, không được coi đã sửa xong.

## 8. Thiết kế phép đối soát không bị tổng bù sai lệch

### 8.1. Bốn tầng nghiệm thu

| Tầng kiểm | Phép thử | Kết quả đạt với DT-06 |
|---|---|---|
| **Tập khóa** | Source keys trừ target keys, chiều ngược lại, duplicate full key | **Đúng 4 khóa**, thiếu/thừa = 0 |
| **Dòng và dấu** | Row count, positive count/sum, negative count/sum | **4 dòng, +240, −120, ròng 120** |
| **Chiều tổ chức** | Company, kỳ, ledger, currency, document status | **A = 0**, **B = 120**, tổng 120 |
| **Story và quyền** | KPI, drill, filters, export theo user | U-A/U-B/U-AB/U-0 đúng phạm vi |

Có thể kiểm thêm theo document/item, posting time và reference để phát hiện tình huống **tổng và row count khớp nhưng hai tập gồm chứng từ khác nhau**. *Set reconciliation* và *value reconciliation* phải đi cùng nhau.

### 8.2. Pseudocode truy vấn đối chiếu

Đoạn dưới đây minh họa **logic trên nguồn được cấp phép**, **không phải SQL trực tiếp trên bảng SAP**. Tên cột tượng trưng cho các trường đã ánh xạ qua CDS/query, staging và model:

~~~sql
-- Cả nguồn và đích phải áp cùng bộ tham số.
-- signed_revenue_million đã chứa dấu gốc/đảo đúng.
-- posting_time_vn được chuẩn hóa về timezone Việt Nam.
SELECT
    company_code,
    COUNT(*)                    AS row_count,
    SUM(signed_revenue_million) AS net_revenue,
    SUM(CASE WHEN signed_revenue_million > 0
             THEN signed_revenue_million ELSE 0 END) AS positive_sum,
    SUM(CASE WHEN signed_revenue_million < 0
             THEN signed_revenue_million ELSE 0 END) AS negative_sum
FROM authorized_revenue_dataset
WHERE source_system = 'S1'
  AND ledger = '0L'
  AND fiscal_year = 2026
  AND posting_date >= '2026-06-01'
  AND posting_date <= '2026-06-30'
  AND posting_time_vn <= '2026-06-30 18:00:00'
  AND document_status = 'POSTED'
  AND currency = 'VND'
  AND company_code IN ('A', 'B')
GROUP BY company_code;
~~~

Đây là dữ liệu đã chuẩn hóa về **triệu VND**, không chia một triệu thêm lần nữa. Nếu nguồn SAP lưu amount bằng đồng, phải kiểm chuyển **đơn vị hiển thị** riêng với đổi **tiền tệ**; không làm tròn quá sớm.

**So tập khóa** dùng đầy đủ **(source_system, company_code, fiscal_year, document_number, line_item)**:

~~~text
Missing = Source keys at 18:00 EXCEPT Target keys at 18:00
Extra   = Target keys at 18:00 EXCEPT Source keys at 18:00

Trước sửa:
  Missing: (S1,A,2026,61002,10)
           (S1,B,2026,62001,10)
           (S1,B,2026,62002,10)
  Extra:   Không có

Sau sửa và nạp bù:
  Missing: Không có
  Extra:   Không có
  COUNT(DISTINCT full_key) = COUNT(target rows) = 4
~~~

Cú pháp query/EXCEPT và quyền đọc khóa phụ thuộc công cụ được cấp phép. Nguyên lý là **so hai tập khóa riêng và so giá trị từng khóa**, không chỉ so tổng.

### 8.3. Không nhân dòng khi nối bản đảo với hóa đơn gốc

Hai dòng A liên quan qua **tham chiếu INV-A**, nhưng mỗi dòng doanh thu có **full key độc lập**. Nếu join fact với bảng reference có quan hệ **một–nhiều** mà không kiểm cardinality, một chứng từ có thể bị nhân thành nhiều dòng, khiến amount bị cộng lặp dù nguồn FI đúng.

1. Fact doanh thu giữ **một dòng trên một full key** trước khi tổng hợp.
2. Reference bản gốc/bản đảo chỉ để **truy quan hệ**, không thay thế full key.
3. Khi enrich, so **row count và key count trước/sau join**; nếu có fan-out hợp lệ, phải thiết kế aggregation tránh nhân measure.
4. Không lọc bản gốc chỉ giữ bản đảo, cũng không cộng bản đảo từ nhiều nhánh join.
5. Sau mọi sửa join, chạy lại **key count + signed sum + per-company**.

## 9. Bảng chẩn đoán sai lệch theo tầng

| Triệu chứng | Nguyên nhân cần kiểm | Hành động có bằng chứng |
|---|---|---|
| Nguồn có dòng âm, staging không có | Filter amount dương, rule loại bản đảo, sai sign mapping | Kiểm extracted/filtered/rejected log, sửa filter, replay L2 |
| Nguồn có B, target không có B | L3 không chạy, watermark nhảy, company filter, job failure | Kiểm last run/offset, phục hồi L3 |
| Target đủ khóa nhưng widget sai | Story/model filters, restricted measure, date/currency dimension | Kiểm dataset, calculation và filter/widget |
| Target có 4 khóa nhưng 5–6 dòng | Append trùng, join 1:n, thiếu full key | Kiểm duplicate, upsert, cardinality |
| A có KPI 0 nhưng không drill được dòng | Có thể thiếu dữ liệu hoặc security filter | Kiểm **hai dòng +120/−120** và quyền drill |
| Trước sửa U-B không có dòng | Dữ liệu B thiếu tại target | Khôi phục L3 trước khi kết luận quyền U-B sai |
| U-B thấy dữ liệu A | Data access sai; filter chỉ mang tính giao diện | Kiểm quyền nguồn/SAC, chart, export |
| Tổng 120 nhưng A/B lệch | Sai lệch công ty bù nhau | So company và full keys, không nghiệm thu tổng |
| Biên giờ bị đếm trùng | Inclusive boundary hoặc overlap delta sai | Chuẩn hóa mốc giờ và merge theo key |
| S/4 và SAC lệch kỳ | Posting date vs billing date, fiscal/calendar, timezone | Chốt hợp đồng; DT-06 dùng posting date |
| Giá trị lớn/nhỏ bất thường | Scale triệu VND, sign hoặc FX bị áp nhầm | Kiểm raw amount, format, unit |
| Job L2 báo success nhưng vẫn thiếu đảo | Rule cũ còn hiệu lực hoặc dòng bị reject | Xem rule version, số extracted/loaded |
| Sau L2 tổng thành 0 | L3 chưa nạp | **Chưa công bố**; hoàn tất L3 |
| Không truy được vì sao total đúng | Thiếu key, lineage, log hoặc timestamp | Lưu full key, snapshot và từng lượt |

**Thứ tự phân tích:** chứng từ nguồn → CDS/query → lọc/trích và lượt nạp → mô hình SAC → story → quyền. Không sửa KPI hoặc nhập thủ công số vào story để che lỗi ba khóa bị thiếu.

## 10. Kiểm thử quyền theo user thật

### 10.1. Ma trận DT-06 sau nạp bù

| User | Phạm vi được phép | Dòng được xem | Tổng được phép xem | Điều kiện bổ sung |
|---|---|---:|---:|---|
| **U-A** | **Chỉ công ty A** | **2** | **0** triệu VND | Thấy +120, −120 của A; không thấy B |
| **U-B** | **Chỉ công ty B** | **2** | **120** triệu VND | Thấy +75, +45 của B; không thấy A |
| **U-AB** | **A và B** | **4** | **120** triệu VND | Drill đủ bốn khóa |
| **U-0** | **Không có quyền** | **Không được xem** | **Không được xem** | Không lộ chi tiết hoặc tổng qua story/query/export |

**Phân biệt số 0 đúng và thiếu dữ liệu:**

- Sau sửa, **U-A thấy tổng 0 nhưng có hai dòng** +120 và −120, bù trừ hợp lệ.
- Trước sửa, **U-B không có dòng nào ở đích** vì L3 chưa nạp; khác bản chất với A có hai dòng bù trừ.
- Sau sửa, U-B thấy **120** là đúng quyền B, **không chứng minh U-B xem được công ty A**.
- **U-0 không được xem tổng**, kể cả KPI 120 mà không có drill; đó vẫn là rò rỉ thông tin.

### 10.2. Thử đủ thao tác trên kết nối thực tế

Với **mỗi user thật**, không dùng tài khoản quản trị để thay:

1. Mở story bằng user mục tiêu; ghi tên connection, model, page, widget và thời điểm.
2. Kiểm KPI, bảng chia company và drill document/item theo quyền.
3. Thử bộ lọc chọn công ty khác; dữ liệu ngoài quyền không xuất hiện.
4. Thử export/download theo chức năng được cấp; tệp không vượt phạm vi.
5. Kiểm bookmark, saved view, sharing và cached result nếu có.
6. Lưu expected/actual, ảnh/log, user và người xác nhận.

Nguồn thực thi security phụ thuộc thiết kế: **SAC data access control/roles**, quyền truy vấn/CDS S/4HANA và identity/connection. Với **import**, kiểm quyền dataset/model/story ở SAC; với **live**, kiểm authorization thực sự phía nguồn. **Story filter không mặc nhiên là ranh giới bảo mật**, và quyền S/4 không tự động được sao chép vào mọi import model.

## 11. Runbook sửa và nạp bù có kiểm soát

### 11.1. Chốt bằng chứng trước thay đổi

Lưu **snapshot đích trước sửa** với đúng một dòng A +120; log **L1 đã nạp**, **L2 loại dòng −120**, **L3 bỏ qua do job dừng**; kèm rule/version, thời gian đọc, row count, source watermark và target keys. Chủ nghiệp vụ xác nhận hợp đồng chỉ tiêu tại mục 3. Không vừa thay đổi công thức doanh thu vừa nạp bù vì sẽ khó truy nguyên tác động của từng sửa đổi.

### 11.2. Các bước và checkpoint

| Bước | Hành động | Checkpoint |
|---|---|---|
| **R1** | Bỏ điều kiện lọc số âm sai, phiên bản hóa rule | Dòng −120 được bảo toàn; business formula không đổi |
| **R2** | Khôi phục **L2** theo cơ chế nguồn hỗ trợ | Full key **61002/10**, giá trị −120; A có hai dòng và tổng 0 |
| **R3** | Khôi phục **L3** bị bỏ qua | Hai full keys **62001/10**, **62002/10**; B = 120 |
| **R4** | Đối chiếu khóa, count, positive/negative/net, A/B | **4 khóa, 4 dòng; A0, B120, tổng120; +240/−120** |
| **R5** | Chạy lại cùng phạm vi theo chiến lược an toàn | Không duplicate hoặc nhân dòng; số dư không đổi |
| **R6** | Thử story, drill, filter, export và các user | Ma trận U-A/U-B/U-AB/U-0 PASS |
| **R7** | Kiểm job tiếp theo và watermark đã hoàn tất | Không bỏ delta tương lai, không retry trùng |
| **R8** | Nhận business/technical/operations sign-off | Chỉ công bố sau khi mọi gate trọng yếu PASS |

**Không cập nhật mốc hoàn tất** chỉ vì L2/L3 báo *success* kỹ thuật; phải xác nhận đủ **lượt, khóa, số dòng và số dư**. Nếu nguồn không hỗ trợ replay/upsert an toàn, phải thiết kế recovery được phê duyệt thay vì tự reset watermark hoặc xóa dữ liệu production.

### 11.3. Chính sách retry idempotent

- Nếu **full key chưa có**, tạo đúng một dòng giữ nguyên signed amount và reference nguồn.
- Nếu **full key đã có**, không append bản sao; nếu cần update theo thay đổi nguồn phải có chính sách và audit.
- Theo từng lượt, lưu **source/extracted/filtered/accepted/rejected/loaded counts** và nguyên nhân các dòng reject.
- Chỉ advance checkpoint cho vùng đã **nạp và kiểm chứng**; không vượt mốc khi ba full keys còn thiếu.
- Giữ invoice gốc và bản đảo là **hai full keys**; cộng theo dấu và không join nhân measure.

Trong DT-06, recovery đầy đủ để lại **4 dòng**, nhưng chỉ **3 dòng được bổ sung** so với trạng thái đích trước sửa.

## 12. Ma trận kiểm thử nghiệm thu

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **DT06-T01 — Hợp đồng nguồn** | 0L, posting date 06/2026, posted, VND triệu, 18:00 | S1/A,B có 4 dòng; không có FX hoặc thuế |
| **DT06-T02 — Khóa đầy đủ** | So system–company–year–document–item | Trước sửa thiếu 3 khóa, sau sửa không thiếu/thừa |
| **DT06-T03 — Tổng trước sửa** | Target chỉ có 61001/10 | Total 120 nhưng A120/B0; **FAIL** |
| **DT06-T04 — Dòng đảo** | Replay L2 sau sửa rule | A có +120 và −120, A0, đủ 2 dòng |
| **DT06-T05 — Dừng sau L2** | L3 chưa chạy | Total đích 0; **chặn công bố** |
| **DT06-T06 — Khôi phục L3** | Replay hai dòng B lúc 17:40/17:50 | B có 2 dòng, B120 |
| **DT06-T07 — Đủ dữ liệu** | Kiểm kết quả sau L3 | A0, B120, total120; 4 dòng; +240/−120 |
| **DT06-T08 — Idempotency** | Chạy lại cùng cửa sổ/batch | Vẫn 4 full keys, 4 dòng, số dư không đổi |
| **DT06-T09 — Join bản đảo** | Enrich reference INV-A với thông tin gốc/đảo | Không fan-out, không nhân amount |
| **DT06-T10 — Quyền U-A** | Dùng user U-A | 2 dòng A, total 0; không thấy B |
| **DT06-T11 — Quyền U-B** | Dùng user U-B sau L3 | 2 dòng B, total 120; không thấy A |
| **DT06-T12 — Quyền U-AB** | Dùng user U-AB | 4 dòng, total 120, drill đủ |
| **DT06-T13 — Quyền U-0** | Dùng user U-0 | Không xem chi tiết hoặc tổng, kể cả export |
| **DT06-T14 — Story/export** | Đổi bộ lọc, drill và xuất theo role | Không vượt quyền, giá trị khớp story |
| **DT06-T15 — Biên giờ** | Kiểm (17:00,17:30] và (17:30,18:00] | Không bỏ/đếm trùng ở biên |
| **DT06-T16 — Lịch vận hành** | Kiểm job và checkpoint cuối | Có log L2/L3, không nhảy watermark/mất delta |

Mỗi test cần **ID, user, nguồn/query, story/model, filters, run ID, rule version, timestamp, expected/actual, số dòng và giá trị, screenshot/export có quyền, owner và PASS/FAIL**. Một test được thực hiện chưa có nghĩa đã đạt. Khi kiểm thử lỗi cố ý, PASS nghĩa là phát hiện đúng hành vi lỗi và chặn publish đúng quy trình.

## 13. Bằng chứng, trách nhiệm và điều kiện công bố lại

### 13.1. Phân định vai trò

| Vai trò | Phải xác nhận hoặc bàn giao |
|---|---|
| **Người phụ trách nghiệp vụ** | Công thức **SUM signed amount** theo posting date và 0L; số đúng **A=0, B=120, tổng=120**; quyết định nghiệp vụ cho phép công bố |
| **Nhóm phát triển/tích hợp** | Full key S1+company+2026+document+item, quy ước bản đảo, filter rule version, log replay và chống join fan-out/duplicate |
| **Nhóm phân tích dữ liệu/SAC** | Model/story, đối chiếu per-company và signed sum, drill-down, bộ lọc, thử U-A/U-B/U-AB/U-0 |
| **Nhóm vận hành** | Thời điểm tác vụ dừng, trạng thái L1/L2/L3, lần chạy bù, watermark, lịch chạy tiếp theo và thời điểm công bố |

### 13.2. Mẫu biên bản đối chiếu và sign-off

~~~text
Case ID:               DT-06 / doanh-thu
Source:                S1; ledger 0L; fiscal year 2026
Period basis:          Posting date 06/2026
Data cut-off:          30/06/2026 18:00, giờ Việt Nam
Currency/unit:         VND, triệu đồng; no FX / no tax
Document filter:       All posted; include signed reversals
Scope:                 Company A + B
Business measure:      SUM(signed revenue)

Full key:              S1 + company + year + document + line
Source rows/net:       4 / 120
Source per company:    A=0 (2 rows); B=120 (2 rows)
Target before:         1 row; A=120, B=0; total=120
Missing before:        61002/10; 62001/10; 62002/10
L1:                    Already loaded; keep 61001/10
L2:                    Rule fixed; -120 replayed and verified
L3:                    Interrupted window replayed; +75,+45 verified
Target after:          4 rows; positive=+240; negative=-120
                       net=120; A=0; B=120; duplicate keys=0
Repeat run:            Same 4 keys, rows and balances
Security:              U-A / U-B / U-AB / U-0 PASS
Story/export:          Filters, drill, model/source lineage PASS
Operations:            Watermark and next schedule verified

Evidence:              <S/4 source query and document keys>
                       <authorized CDS/query and filters>
                       <L1/L2/L3 logs, rule version, row counts>
                       <SAC model/story, timestamp and results>
                       <security tests and permitted exports>
Business sign-off:     <owner and approval timestamp>
Technical sign-off:    <development, analytics, operations>
Republished at:        <timestamp after all gates PASS>
~~~

**Điều kiện công bố lại:** (1) công thức và nguồn đúng; (2) đủ 4 khóa và 4 dòng; (3) A/B/net/positive/negative khớp; (4) retry không duplicate; (5) L2/L3 có log; (6) quyền cả bốn user đạt; (7) lịch tiếp theo/watermark an toàn; (8) chủ nghiệp vụ và vận hành ký xác nhận. Nếu còn một lỗi trọng yếu, **không công bố**, dù một widget đang hiện **120**.

### 13.3. Giữ riêng vấn đề kỳ hóa đơn

DT-06 **không** phải ca so doanh thu theo **billing date** với doanh thu theo **posting date**, không yêu cầu quy đổi tỷ giá hoặc thuế. Mọi dòng đã post và cùng VND. Nếu cần kiểm kỳ hóa đơn với kỳ nghiệm thu, phải dùng **bộ dịch vụ và định nghĩa riêng**; không trộn vào ca thiếu nạp L2/L3.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao tổng trên story trước sửa đúng **120** mà chưa đạt nghiệm thu?

**Câu 2.** Nếu chỉ khôi phục L2, đích có bao nhiêu dòng, A/B/tổng là bao nhiêu? Có được công bố không?

**Câu 3.** Sau nạp đầy đủ, positive sum, negative sum và net sum lần lượt bằng bao nhiêu?

**Câu 4.** Tại sao company A tổng 0 sau sửa không đồng nghĩa “không có dữ liệu”?

**Câu 5.** Full key an toàn khi nạp bù là gì? Vì sao không dùng riêng reference INV-A?

**Câu 6.** U-B nhìn thấy 2 dòng B và tổng 120. Điều này chứng minh U-B xem được A không?

**Câu 7.** Vì sao không cập nhật checkpoint hoàn tất ngay khi L2 xong hoặc L3 báo success kỹ thuật?

**Câu 8.** Khi thấy story sai, có nên sửa measure ở SAC ngay không?

**Tự đối chiếu:**

1. **Sai lệch công ty bù nhau:** A thừa **+120**, B thiếu **−120** so với nguồn; target chỉ có 1/4 dòng.
2. **2 dòng**, A **0**, B **0**, tổng **0**; **không công bố** vì hai dòng L3 của B còn thiếu so với snapshot 18:00.
3. **+240**, **−120**, **120** triệu VND; bốn full keys duy nhất.
4. A có **hai dòng +120/−120** đã post và bù trừ; row count 2 khác hoàn toàn không có dữ liệu.
5. **(S1, company code, fiscal year 2026, document number, line item)**; INV-A là reference nghiệp vụ, không là khóa fact và có nguy cơ join nhân dòng.
6. **Không.** Phải thử filter, drill, export để chắc chắn U-B không thấy A; quyền dựa trên user thật, không dựa vào số tổng.
7. Phải chứng minh **từng lượt, số dòng thực nạp, rule version, đủ khóa, cân từng công ty và lịch kế tiếp**, không chỉ success kỹ thuật.
8. **Không sửa mù quáng.** Nguồn DT-06 đúng nhưng L2 lọc dòng âm và L3 chưa chạy; sửa story để bù số sẽ che lỗi thiếu ba dòng.

**Ghi nhớ khi làm SAP Functional:** đối chiếu SAC và S/4HANA cần đi từ **định nghĩa chỉ tiêu, snapshot nguồn → đúng kỳ/ledger/currency/trạng thái/company → khóa chứng từ và bản đảo → nhật ký nạp, model, story → drill/filter/export theo quyền → ký xác nhận**. **Tổng ròng bằng nhau không phải bằng chứng nghiệm thu** nếu từng công ty, từng dòng hoặc quyền truy cập còn sai.
