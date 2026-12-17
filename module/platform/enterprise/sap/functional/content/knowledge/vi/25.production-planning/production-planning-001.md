# Liên kết nhu cầu bán hàng, dự báo và kế hoạch sản xuất trong SAP

## Mục tiêu và phạm vi

Trong doanh nghiệp sản xuất, bộ phận kinh doanh nhận đơn hàng theo ngày, bộ phận lập kế hoạch dự báo nhu cầu theo tuần hoặc tháng, còn nhà máy cần biết **sản xuất mặt hàng nào, số lượng bao nhiêu, vào thời điểm nào và cần những nguyên vật liệu gì**. Nếu ba nguồn thông tin này không được liên kết, doanh nghiệp dễ sản xuất dư sản phẩm chậm bán, thiếu hàng cho đơn đã cam kết hoặc mua vật tư không đúng thời điểm.

Bài học thuộc phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP liên quan đến bán hàng, hoạch định sản xuất, mua hàng, tồn kho và kiểm soát chi phí; đối chiếu dữ liệu chủ, chứng từ và các tác động giữa phân hệ để tìm sai lệch. Trọng tâm là quy trình SAP PP (Production Planning) liên kết với SD (Sales and Distribution), MM (Materials Management) và, ở giai đoạn thực hiện, FI/CO (Financial Accounting/Controlling). Các mã giao dịch nêu dưới đây là ví dụ thường dùng trong hệ thống SAP ERP/SAP S/4HANA; màn hình, ứng dụng Fiori và chức năng khả dụng phụ thuộc phiên bản, cấu hình và quyền của từng doanh nghiệp.

Sau bài này, người học có thể:

1. Phân biệt dự báo bán hàng, nhu cầu độc lập dự kiến (PIR), đơn bán hàng thực tế và nhu cầu phụ thuộc của vật tư.
2. Giải thích cách chiến lược lập kế hoạch quyết định việc kết hợp PIR với đơn bán hàng, tránh tính trùng nhu cầu.
3. Truy vết nhu cầu từ SD qua Demand Management, MRP, lệnh kế hoạch, nguyên vật liệu và năng lực sản xuất.
4. Tính thử nhu cầu ròng, khối lượng sản xuất và nhu cầu vật tư từ một bộ dữ liệu thống nhất.
5. Kiểm tra sai lệch giữa kế hoạch và thực hiện, xác định dữ liệu chủ hoặc thiết lập cần xem xét.

## 1. Các lớp nhu cầu và quyết định sản xuất

| Khái niệm | Ý nghĩa nghiệp vụ | Đầu vào, đơn vị quản lý | Vai trò trong SAP |
|---|---|---|---|
| **Dự báo bán hàng (sales forecast)** | Ước lượng nhu cầu tương lai dựa trên lịch sử, mùa vụ, chương trình bán hàng và thông tin thị trường | Sản phẩm hoặc nhóm sản phẩm, thị trường, kỳ thời gian, số lượng | Là đầu vào cho S&OP/IBP hoặc quy trình lập kế hoạch; **dự báo chưa mặc nhiên là yêu cầu mà MRP xử lý** |
| **Nhu cầu độc lập dự kiến (PIR – Planned Independent Requirement)** | Nhu cầu sản phẩm hoàn chỉnh được chuyển thành yêu cầu lập kế hoạch cho nhà máy | Material, plant, kỳ/ngày yêu cầu, số lượng, phiên bản nếu áp dụng | Demand Management lưu giữ và cung cấp nhu cầu cho MRP theo chiến lược đã chọn |
| **Đơn bán hàng (sales order)** | Yêu cầu có khách hàng, mặt hàng, số lượng và ngày giao/nhận cụ thể | Chứng từ SD, item, schedule line, plant, ngày và số lượng yêu cầu | Có thể tạo nhu cầu bán hàng và/hoặc tiêu thụ PIR, tùy chiến lược lập kế hoạch và loại nhu cầu |
| **Nhu cầu phụ thuộc (dependent requirement)** | Số linh kiện, nguyên vật liệu cần để làm ra sản phẩm cấp trên | Cấu trúc BOM, lượng sản xuất, ngày cần vật tư | Được MRP tính từ kế hoạch sản xuất sau khi khai triển BOM |
| **Nhu cầu ròng (net requirement)** | Phần thiếu sau khi cân đối nhu cầu với tồn kho và nguồn cung hợp lệ | Nhu cầu, tồn khả dụng, lệnh nhập/nhận đã lên lịch, tồn an toàn, quy tắc lô | Là căn cứ đề xuất lệnh kế hoạch hoặc đề nghị mua hàng |

Không nên coi các đại lượng trên là những số cần cộng thẳng với nhau. Đặc biệt, **cùng một nhu cầu thị trường** có thể đã nằm trong dự báo và tiếp tục xuất hiện dưới dạng đơn bán hàng. Cách hai nguồn này tương tác phải được xác định bằng chiến lược lập kế hoạch và quy tắc tiêu thụ dự báo.

Quy trình thường đi qua ba mức:

- **Kế hoạch tổng hợp:** dự báo, S&OP (Sales and Operations Planning) hoặc SAP Integrated Business Planning (SAP IBP) cân đối nhu cầu với mục tiêu tồn kho và công suất ở mức tổng hợp. SAP IBP là giải pháp có thể tích hợp, không phải thành phần bắt buộc của mọi triển khai PP.
- **Kế hoạch tác nghiệp:** Demand Management lưu PIR; MPS/MRP cân đối nhu cầu ở cấp material–plant, khai triển BOM và đề xuất cung ứng theo các tham số dữ liệu chủ.
- **Điều hành sản xuất:** người lập kế hoạch kiểm tra khả năng thực thi, chuyển lệnh kế hoạch thành lệnh sản xuất, xác nhận công đoạn, xuất vật tư và nhập thành phẩm.

~~~mermaid
flowchart LR
    A["Dữ liệu bán hàng và thị trường"] --> B["Dự báo nhu cầu"]
    B --> C["PIR / Demand Management"]
    D["Đơn bán hàng SD"] --> E["Nhu cầu theo chiến lược lập kế hoạch"]
    C --> E
    E --> F["MRP theo material và plant"]
    G["Tồn kho, nguồn cung, tồn an toàn, lead time"] --> F
    H["BOM, định mức, dữ liệu chủ sản xuất"] --> F
    F --> I["Lệnh kế hoạch thành phẩm"]
    F --> J["Nhu cầu linh kiện / đề nghị mua MM"]
    I --> K["Kiểm tra công suất, chuyển lệnh sản xuất"]
    K --> L["Xác nhận sản xuất, xuất và nhập kho"]
    L --> M["Thành phẩm sẵn sàng cho giao hàng SD"]
~~~

**Điểm kiểm soát quan trọng:** MRP tạo *đề xuất cung ứng* dựa trên dữ liệu tại thời điểm chạy. Lệnh kế hoạch (planned order) chưa đồng nghĩa sản phẩm đã được làm ra, và bản thân nó không tạo bút toán kế toán. Việc xuất/nhập hàng thực tế, xác nhận sản xuất và các nghiệp vụ liên quan mới phát sinh chứng từ vật tư, chi phí hoặc bút toán theo cấu hình.

## 2. Dữ liệu chủ và thiết lập quyết định kết quả MRP

Trước khi giải thích vì sao MRP tạo một con số, cần xác minh các yếu tố quyết định cách hệ thống diễn giải nhu cầu:

| Đối tượng | Nội dung phải khớp | Câu hỏi kiểm chứng |
|---|---|---|
| **Material master – thành phẩm** | Mã vật tư, plant, MRP type/controller, lot-sizing procedure, procurement type, safety stock, planning strategy group, thời gian sản xuất và các tham số lập kế hoạch | Thành phẩm có được lập kế hoạch tại đúng nhà máy? MRP có xử lý nó? Đơn hàng được làm theo lô nào? |
| **Material master – linh kiện** | Procurement type, planned delivery time hoặc in-house production time, quy tắc tồn kho, lot size, nguồn cung | MRP sẽ đề nghị mua hay sản xuất linh kiện? Vật tư đến kịp lúc cần dùng không? |
| **BOM (Bill of Materials)** | Thành phần, định mức sử dụng, đơn vị tính, hiệu lực theo ngày/nhà máy, tỷ lệ hao hụt nếu có | Một đơn vị thành phẩm cần bao nhiêu đơn vị từng nguyên vật liệu? |
| **Routing / work center** | Công đoạn, định mức thời gian, nơi thực hiện, lịch năng lực sản xuất | Một lệnh cần bao nhiêu giờ máy/giờ công và có vượt năng lực từng kỳ không? |
| **Production version khi áp dụng** | Liên kết cách sản xuất với BOM và routing phù hợp theo ngày, số lượng và quy tắc chọn | Hệ thống có chọn đúng phương án sản xuất hợp lệ không? |
| **Sales order SD** | Material, plant giao hàng, quantity, requested delivery date, schedule line và loại nhu cầu | Đơn bán hàng đi vào MRP ở ngày nào? Có đúng plant hoặc có bị chặn truyền nhu cầu không? |
| **Chính sách kế hoạch** | Chiến lược sản xuất, khoảng thời gian tiêu thụ PIR, planning time fence, lịch làm việc, ngày nhận hàng và mục tiêu tồn kho | Vì sao đơn bán hàng tiêu thụ hoặc không tiêu thụ PIR? Vì sao đề xuất cung ứng xuất hiện sớm/muộn? |

Các giao dịch tham chiếu tùy hệ thống: **MM03** xem material master, **CS03** xem BOM, **CA03** xem routing, **CR03** xem work center, **VA03** xem sales order. Đừng kết luận lỗi MRP chỉ từ một màn hình: cùng mã vật tư nhưng khác plant, thời điểm hiệu lực hoặc đơn vị tính có thể cho kết quả khác nhau.

### 2.1. Chiến lược lập kế hoạch và cách ghép đơn hàng với dự báo

Một số chiến lược tiêu biểu:

| Chiến lược | Logic chính | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| **10 – Make-to-Stock (MTS)** | Sản xuất để tồn kho theo PIR; đơn bán hàng được đáp ứng từ tồn kho theo logic chiến lược | Sản phẩm sản xuất hàng loạt, nhu cầu tương đối ổn định | Nhu cầu bán hàng không được tự động cộng như một nguồn lập kế hoạch độc lập bên cạnh PIR theo cách của chiến lược 40 |
| **20 – Make-to-Order (MTO)** | Lập kế hoạch/sản xuất chủ yếu theo từng đơn bán hàng; thường quản lý cung ứng theo đơn | Sản phẩm cá biệt, cần gắn chi phí hoặc số lượng với đơn | Không thể mặc định dùng công thức tiêu thụ PIR của MTS cho MTO |
| **40 – Planning with Final Assembly** | Dựa vào PIR để chuẩn bị trước; đơn bán hàng trong phạm vi tiêu thụ sẽ giảm PIR tương ứng; phần đơn vượt PIR vẫn là nhu cầu | Sản phẩm vừa cần dự báo vừa cần đáp ứng đơn phát sinh | Kết quả phụ thuộc consumption mode, khoảng backward/forward consumption, ngày yêu cầu và thiết lập demand management |

**Tiêu thụ PIR (PIR consumption)** không phải thao tác trừ số tùy ý trên Excel. Trong cấu hình chiến lược 40, hệ thống tìm PIR phù hợp theo ngày, kỳ và khoảng tiêu thụ đã định; khi đơn bán hàng đến, phần PIR được tiêu thụ không còn là nhu cầu cộng thêm. Nếu đơn bán hàng đến ngoài khoảng tiêu thụ, ở plant khác hoặc mang loại nhu cầu không phù hợp, cả PIR và đơn bán hàng có thể cùng hiện diện. Khi đó phải kiểm tra cấu hình và dữ liệu nguồn trước khi gọi đây là trùng lặp.

## 3. Ví dụ xuyên suốt: từ dự báo đến lượng cần sản xuất

Một doanh nghiệp sản xuất thành phẩm **FG-100** tại **plant 1000**, lập kế hoạch theo tuần với **chiến lược 40**. Bộ phận kế hoạch đưa dự báo vào PIR. Bộ phận bán hàng ghi nhận các đơn đã được xác định. Mỗi tuần trong ví dụ là một khoảng tiêu thụ độc lập: giả định đơn bán hàng chỉ tiêu thụ PIR của **chính tuần đó**, không chuyển sang tuần trước hoặc sau. Đây là giả định để tính tay; SAP thực tế có thể cho kết quả khác theo ngày yêu cầu và cấu hình consumption.

Các điều kiện bổ sung:

- Đơn vị của FG-100 là **chiếc**. Tồn kho khả dụng đầu tuần 1: **20 chiếc**; mục tiêu tồn an toàn cuối mỗi tuần: **10 chiếc**.
- Lượng nhận đã cố định từ các lệnh có sẵn lần lượt là **30, 40, 0, 50 chiếc** trong tuần 1 đến 4; không tính lượng này lặp lại khi tạo đề xuất mới.
- Giả định lot size **exact lot**, không có bội số lô, tỷ lệ hao hụt, giữ hàng, tồn bị khóa hoặc nguồn cung/nhu cầu khác; tất cả lượng nhận nằm trong kỳ có thể dùng để đáp ứng nhu cầu.
- Bảng tính lượng **cần nhận thành phẩm** theo tuần. Muốn biến lượng cần nhận thành ngày bắt đầu sản xuất phải còn xét thời gian sản xuất và lịch làm việc.

### 3.1. Từ PIR và sales order đến nhu cầu hợp lệ

| Tuần | PIR từ dự báo (chiếc) | Đơn bán hàng (chiếc) | PIR còn lại sau tiêu thụ | Tổng nhu cầu cho MRP |
|---|---:|---:|---:|---:|
| 1 | 100 | 80 | 20 | **100** |
| 2 | 120 | 140 | 0 | **140** |
| 3 | 90 | 60 | 30 | **90** |
| 4 | 110 | 130 | 0 | **130** |

Với các giả định trên:

~~~text
PIR còn lại              = max(0, PIR - số lượng đơn bán hàng tiêu thụ PIR)
Tổng nhu cầu cho MRP     = đơn bán hàng + PIR còn lại
                         = max(PIR, đơn bán hàng)  [chỉ trong ví dụ này]
~~~

Ví dụ tuần 2: khách đặt 140 chiếc, PIR là 120 chiếc, nên đơn hàng tiêu thụ hết 120 chiếc PIR; **20 chiếc vượt dự báo** vẫn phải được cung ứng. Nếu cộng trực tiếp 140 + 120 = 260 chiếc sẽ đếm lại cùng một nhu cầu. Tuần 1 có 80 chiếc đã thành đơn hàng, 20 chiếc dự báo chưa thành đơn; tổng nhu cầu vẫn là 100 chiếc.

### 3.2. Từ nhu cầu hợp lệ đến nhu cầu ròng

Với mức tồn an toàn cố định của bài toán, lượng nhận mới tối thiểu để không giảm dưới mức tồn an toàn cuối tuần:

~~~text
Lượng cần nhận mới = max(0,
    nhu cầu trong tuần + tồn an toàn mục tiêu
    - tồn khả dụng đầu tuần - lượng nhận đã cố định trong tuần)

Tồn cuối tuần = tồn đầu tuần + lượng nhận cố định
              + lượng nhận mới - nhu cầu trong tuần
~~~

| Tuần | Tồn đầu (chiếc) | Nhu cầu MRP (chiếc) | Nhận đã cố định (chiếc) | **Nhận mới cần lập kế hoạch (chiếc)** | Tồn cuối (chiếc) |
|---|---:|---:|---:|---:|---:|
| 1 | 20 | 100 | 30 | **60** | 10 |
| 2 | 10 | 140 | 40 | **100** | 10 |
| 3 | 10 | 90 | 0 | **90** | 10 |
| 4 | 10 | 130 | 50 | **80** | 10 |
| **Tổng** | — | **460** | **120** | **330** | — |

Kiểm tra tuần 2: 10 + 40 + 100 − 140 = **10 chiếc tồn cuối**. Không cộng tồn đầu từng tuần để lập một tổng cộng, vì tồn cuối tuần trước chuyển sang đầu tuần sau. Tổng nhu cầu 460 chiếc được đáp ứng từ 20 chiếc tồn ban đầu, 120 chiếc nhận đã cố định, 330 chiếc nhận mới và còn lại 10 chiếc tồn cuối: **20 + 120 + 330 − 460 = 10**.

MRP có thể sinh các **planned orders** để đáp ứng 60, 100, 90, 80 chiếc theo ngày cần nhận. Đó là số lượng minh họa, không bảo đảm luôn đúng số lệnh hoặc số lượng thực tế: SAP còn áp dụng lịch, lead time, lot size, tồn kho hợp lệ, ngày hiệu lực, firming và các quy tắc MRP khác. Nếu sản xuất mất một tuần, planned order cần được lập lịch để có thể **nhận** vào tuần yêu cầu, nghĩa là thời điểm bắt đầu/release phải sớm hơn.

### 3.3. Khai triển BOM sang nhu cầu nguyên vật liệu

Giả sử BOM hợp lệ cho FG-100 có định mức:

| Linh kiện | Định mức cho 1 FG-100 | Đơn vị |
|---|---:|---|
| **RM-A** | 2 | chiếc |
| **RM-B** | 1 | chiếc |

Nếu các planned orders 60, 100, 90, 80 chiếc được lập như ví dụ và bỏ qua tồn kho, hao hụt, nguồn cung khác ở **cấp linh kiện**, nhu cầu phụ thuộc tính theo lượng sản xuất là:

| Tuần nhận thành phẩm | Planned order FG-100 | Nhu cầu RM-A | Nhu cầu RM-B |
|---|---:|---:|---:|
| 1 | 60 | 120 | 60 |
| 2 | 100 | 200 | 100 |
| 3 | 90 | 180 | 90 |
| 4 | 80 | 160 | 80 |
| **Tổng** | **330** | **660** | **330** |

**Ngày cần linh kiện** thường gắn với thời điểm cấp phát/bắt đầu công đoạn sử dụng, không nhất thiết trùng tuần thành phẩm được nhập kho. Khi chạy MRP đa cấp, hệ thống sẽ tiếp tục trừ tồn và nguồn cung của từng RM-A, RM-B, xét procurement type, lot size và lead time trước khi đề xuất mua hoặc sản xuất linh kiện. Do đó **660 RM-A** là *nhu cầu phụ thuộc gộp trong ví dụ*, không mặc nhiên là lượng phải mua.

### 3.4. Kiểm tra công suất trước khi chốt lịch

Giả sử công đoạn trọng yếu cần **0,25 giờ máy/chiếc FG-100**, năng lực khả dụng của work center trong mỗi tuần là **20 giờ máy**. Với 100 chiếc dự kiến hoàn thành tuần 2, tải tính theo định mức đơn giản bằng:

~~~text
Tải tuần 2           = 100 chiếc x 0,25 giờ/chiếc = 25 giờ
Công suất khả dụng   = 20 giờ
Vượt tải             = 25 - 20 = 5 giờ
Mức sử dụng          = 25 / 20 x 100% = 125%
~~~

Ví dụ một phương án điều chỉnh khả thi về **số lượng** là sản xuất sớm 20 chiếc ở tuần 1, nếu lịch và năng lực tuần 1 cho phép: planned receipt tuần 1 tăng từ 60 lên 80 chiếc (15 giờ lên 20 giờ), planned receipt tuần 2 giảm từ 100 xuống 80 chiếc (25 giờ xuống 20 giờ). Tồn cuối tuần 1 tăng thành 30 chiếc và chuyển sang tuần 2; tồn cuối tuần 2 vẫn là 10 chiếc. Trước khi quyết định, phải kiểm tra thời điểm sẵn vật tư, thời gian sản xuất, chi phí lưu kho, giới hạn thay đổi lệnh và các cam kết giao hàng.

MRP tiêu chuẩn tập trung xác định **vật tư và thời điểm cung ứng**; một đề xuất MRP không mặc nhiên chứng minh công suất hữu hạn đã được xếp. Quy trình có thể cần capacity evaluation/leveling trong PP hoặc lập lịch chi tiết bằng PP/DS nếu doanh nghiệp sử dụng.

## 4. Các bước vận hành và kiểm chứng trên SAP

### Bước 1. Chốt nguồn nhu cầu và quy tắc kế hoạch

Bộ phận kinh doanh và lập kế hoạch thống nhất cùng một mã sản phẩm, plant, đơn vị tính, phiên bản dự báo và mốc thời gian. Dự báo có thể đến từ lịch sử bán hàng, hoạt động S&OP, SAP IBP hoặc công cụ khác. Cần ghi rõ giá trị dự báo được chuyển thành PIR qua quy trình nào, vào ngày nào, và có được phép cập nhật PIR đã nằm trong kỳ đóng kế hoạch hay không.

Khi đối soát dự báo với đơn hàng, xác định **mức hạt dữ liệu**: dự báo theo tháng nhưng đơn theo ngày phải được phân bổ thành kỳ phù hợp; không được so sánh hai con số khác kỳ, khác plant hoặc khác đơn vị tính như thể cùng một tập dữ liệu.

### Bước 2. Kiểm tra PIR và điều kiện tiêu thụ

- Trên hệ thống có giao dịch cổ điển, **MD61** dùng nhập PIR, **MD62** thay đổi và **MD63** hiển thị; doanh nghiệp có thể sử dụng ứng dụng Fiori tương đương.
- Kiểm tra material, plant, ngày/kỳ, quantity, phiên bản và tính liên quan tới hoạch định của PIR.
- Xem chiến lược lập kế hoạch của material và logic consumption mode, backward/forward consumption. Cần biết đơn hàng có được phép tiêu thụ PIR của kỳ trước/kỳ sau hay không.

**Dấu hiệu cần điều tra:** PIR vẫn còn nguyên mặc dù đã có đơn bán hàng tương ứng; hoặc PIR biến mất dù chưa có đơn hàng. Không chỉnh thẳng số PIR để “khớp” trước khi xác minh loại nhu cầu, ngày yêu cầu, chiến lược và lịch sử thay đổi.

### Bước 3. Kiểm tra nhu cầu từ SD

Mở đơn bán hàng trong **VA03** hoặc ứng dụng tương ứng để đối chiếu material, plant, số lượng, requested date và các schedule lines. Phải phân biệt **ngày khách yêu cầu**, **ngày được xác nhận** sau kiểm tra khả dụng và **ngày nhu cầu đi vào lập kế hoạch**; tùy cấu hình, ba mốc không nhất thiết trùng nhau.

Kiểm tra xem item/schedule line có truyền yêu cầu sang MRP hay không, có bị hủy hoặc thay đổi số lượng hay không. Một đơn không tham gia MRP do điều kiện truyền nhu cầu sẽ không được xử lý giống đơn có nhu cầu hợp lệ dù cùng hiển thị trên báo cáo bán hàng.

### Bước 4. Chạy MRP và đối chiếu stock/requirements

Tùy hệ thống, có thể dùng **MD01N** cho MRP Live trong SAP S/4HANA, hoặc giao dịch MRP cổ điển như **MD02** khi phù hợp. Phạm vi chạy (plant, material, cấp BOM, chế độ lập kế hoạch) cần được lựa chọn theo quy trình nội bộ. Dùng **MD04** để phân tích danh sách tồn kho/nhu cầu hiện tại theo material–plant và xem các dòng PIR, sales order, stock, scheduled receipt, planned order hoặc purchase requisition.

Trong MD04, lần theo từng mốc ngày để trả lời: “Số lượng thiếu nào làm planned order này xuất hiện?” Đồng thời kiểm tra **exception messages** về thiếu hàng, ngày không khả thi, đề xuất đổi ngày/khối lượng và các tình trạng lập kế hoạch khác. MD04 là góc nhìn động, vì vậy kết quả có thể thay đổi khi chứng từ hoặc số lượng tồn thay đổi.

### Bước 5. Từ planned order đến kế hoạch có thể thực thi

Kiểm tra lệnh kế hoạch, ngày bắt đầu/ngày kết thúc, số lượng, BOM/phương án sản xuất và nguồn lực. Có thể dùng các chức năng planned order như **MD11/MD12** khi khả dụng, rồi chuyển thành **production order** theo quy trình PP của doanh nghiệp. Kiểm tra tải work center qua công cụ đánh giá năng lực hoặc giải pháp lập lịch đang dùng; chỉ release sau khi xác minh sẵn sàng vật tư, máy, nhân lực và các ràng buộc thực tế.

Lệnh kế hoạch chỉ phản ánh **dự kiến**. Production order được xác nhận và ghi nhận các nghiệp vụ thực hiện như xuất nguyên vật liệu, xác nhận công đoạn, nhập thành phẩm. Các phát sinh thực tế có thể làm sai khác lượng tồn và chi phí so với số liệu MRP đã tính.

### Bước 6. Cập nhật kế hoạch có kiểm soát

Đơn hàng mới, khách đổi ngày giao, dự báo tăng/giảm hoặc nguyên vật liệu bị chậm đều có thể làm thay đổi kế hoạch. Khi tái chạy MRP, kiểm tra lệnh nào đã **firmed**, lệnh nào có thể thay đổi và khoảng đóng kế hoạch (planning time fence) đã thiết lập. Ghi nhận nguyên nhân đổi kế hoạch và trao đổi với SD trước khi thay đổi cam kết giao hàng.

## 5. Đối chiếu liên phân hệ và tác động chứng từ

Một nhân sự SAP Functional cần nối được **nguyên nhân ở đầu nguồn** với **kết quả ở cuối nguồn**:

| Điểm đối chiếu | Nguồn và bằng chứng | Cách nhận biết sai lệch |
|---|---|---|
| Dự báo ↔ PIR | Tập dự báo đã phê duyệt so với PIR trong Demand Management (ví dụ MD63) | Khác plant, kỳ, phiên bản, đơn vị tính hoặc chưa chuyển dự báo thành PIR |
| PIR ↔ đơn bán hàng | PIR và sales order/schedule line trong MD04, chứng từ SD trong VA03 | Đơn bán hàng chưa tiêu thụ PIR, tiêu thụ sai kỳ, hoặc nhu cầu bị loại khỏi MRP |
| Nhu cầu ↔ planned order | MD04, chi tiết planned order, tham số lot size và stock/scheduled receipts | Thiếu stock hoặc receipt, dữ liệu thời gian sai, planning time fence, planned order bị firm |
| Planned order ↔ BOM/linh kiện | BOM có hiệu lực, dependent requirements và kết quả MRP của RM-A/RM-B | BOM sai phiên bản, khác đơn vị tính, ngày hiệu lực không phù hợp, hao hụt hoặc định mức chưa cập nhật |
| Lệnh sản xuất ↔ số lượng thực tế | Production order, xác nhận công đoạn, chứng từ xuất vật tư và nhập thành phẩm | Lệnh đã tạo nhưng chưa release, sản lượng thực tế khác kế hoạch, tiêu hao vượt định mức |
| Vật tư/thành phẩm ↔ FI/CO | Material documents, giá trị tồn kho, chi phí lệnh sản xuất và chứng từ kế toán liên quan | Bút toán/chi phí chỉ xuất hiện ở các giao dịch thực hiện phù hợp; planned order chưa phải bút toán FI |

Trong một quy trình sản xuất rời rạc phổ biến, xuất nguyên vật liệu cho production order có thể dùng **movement type 261**, nhập thành phẩm có thể dùng **101**. Hệ thống sẽ cập nhật lượng tồn và, với vật tư được định giá, ghi nhận tác động giá trị/chi phí theo cấu hình. Mã movement và đường đi bút toán phụ thuộc mô hình doanh nghiệp; không được suy luận rằng mọi planned order hoặc mọi lần chạy MRP đều sinh FI document.

Ví dụ đối chiếu tình huống tuần 2:

1. Sales order xác định 140 chiếc, PIR là 120 chiếc; kiểm tra trong MD04 xem còn nhu cầu độc lập dự kiến hay không và đơn hàng xuất hiện ở ngày nào.
2. Tồn từ tuần 1 là 10 chiếc, scheduled receipt 40 chiếc; kiểm tra trạng thái chứng từ của 40 chiếc và việc hệ thống có coi đó là receipt hợp lệ.
3. Planned receipt cần thêm theo giả định là 100 chiếc; đối chiếu vì sao hệ thống tạo một hoặc nhiều planned orders, ngày nhận dự kiến và lot size.
4. Với lệnh 100 chiếc, kiểm tra nhu cầu gộp 200 RM-A và 100 RM-B rồi trừ tồn/receipt của từng nguyên vật liệu; kiểm tra điểm nghẽn 25 giờ so với 20 giờ năng lực.
5. Khi sản xuất hoàn tất, so lệnh thực tế với nhập thành phẩm và tiêu hao vật tư; chỉ khi ghi nhận thực hiện mới đối chiếu các phát sinh chi phí liên quan.

## 6. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Khả năng cần kiểm tra | Hành động xác minh |
|---|---|---|
| Kế hoạch lớn bất thường, gần bằng PIR + sales order | Forecast và đơn hàng bị tính như hai nguồn độc lập | Kiểm tra strategy group, requirements type/class, ngày và consumption period trong MD04 |
| Có đơn hàng nhưng MRP không tạo đề xuất | Không có nhu cầu truyền sang MRP, đã đủ stock/receipt, vật tư không chạy MRP hoặc bị ràng buộc bởi firming | Xác minh schedule line, MRP type, stock/receipts, exception messages, planning time fence |
| PIR đúng tổng tháng nhưng thiếu ở một tuần | Phân bổ forecast theo thời gian khác ngày giao hoặc cửa sổ tiêu thụ | So ngày yêu cầu, calendar và kỳ/phiên bản PIR; không chỉ so tổng tháng |
| Planned order nhiều hơn lượng thiếu tính tay | Quy tắc lot size, minimum lot, rounding value, safety stock hoặc scrap | Xem material master và BOM; tính lại từng bước theo đúng tham số |
| Có kế hoạch thành phẩm nhưng nguyên vật liệu đến muộn | Lead time, nguồn mua, ngày sử dụng trong BOM/routing, hoạch định đa cấp | Kiểm tra planned order ở cấp trên và stock/requirements của từng linh kiện |
| Có đủ vật tư nhưng không thể giao đúng ngày | Công suất work center, lịch nghỉ, lead time hoặc thời gian chuẩn | Kiểm tra capacity evaluation, lịch công đoạn, phương án đổi lô/chuyển tải |
| Số lượng trong báo cáo bán hàng khác MD04 | Plant, ngày, status item, schedule line, unit of measure hoặc điều kiện transfer of requirements | Đối chiếu từng dòng dữ liệu gốc trước khi kết luận thiếu nhu cầu |
| Tồn thực tế khác tồn đã dùng trong kế hoạch | Phiếu nhập/xuất chưa hạch toán, stock bị giới hạn sử dụng, thời điểm chụp dữ liệu khác nhau | Đối chiếu material documents, stock type và thời điểm chạy MRP |

Một lỗi không nên xử lý bằng cách “chỉnh cho ra số” khi chưa tìm nguyên nhân: nếu người dùng tăng PIR để bù cho sales order không vào MRP, sau khi sửa luồng SD, MRP có thể sinh **cung ứng dư**. Cần sửa dữ liệu chủ/quy trình nguồn, chạy lại kế hoạch theo thẩm quyền và kiểm tra lại toàn bộ chuỗi.

## 7. Chỉ số theo dõi chất lượng liên kết kế hoạch

Đối chiếu kế hoạch theo kỳ và cùng phạm vi material–plant:

- **Forecast accuracy:** đo sai lệch giữa forecast và nhu cầu thực tế của kỳ tương ứng, ví dụ WAPE = tổng trị tuyệt đối (Forecast − Actual) / tổng Actual × 100%, khi tổng Actual > 0. WAPE nhỏ thường cho thấy mức sai lệch tổng thấp hơn; cần xem cả mặt hàng cụ thể để tránh che giấu sai số bù trừ.
- **Forecast bias:** tổng (Forecast − Actual) / tổng Actual × 100%, khi mẫu số > 0. Giá trị dương phản ánh thiên hướng dự báo cao trong quy ước này, âm phản ánh dự báo thấp.
- **Độ ổn định kế hoạch:** số lần thay đổi ngày/số lượng planned order hoặc production order sau khi đã chốt, đặc biệt trong planning time fence.
- **Mức đáp ứng đơn hàng:** tỷ lệ đơn hàng giao đúng số lượng và ngày cam kết; phải lấy cùng định nghĩa về ngày cam kết và ngày thực giao.
- **Tồn kho và quá tải công suất:** ngày tồn kho, số kỳ thiếu/dư hàng, tải so với năng lực ở các work center trọng yếu.

Các KPI này bổ sung cho nhau: dự báo chính xác nhưng BOM sai vẫn gây thiếu vật tư; đủ tồn kho nhưng công suất nghẽn vẫn gây trễ; nâng tồn kho để tránh trễ có thể làm tăng vốn bị giam.

## 8. Bài thực hành và tự đối chiếu

**Bối cảnh:** Thành phẩm **FG-200** được hoạch định theo chiến lược 40 tại plant 1000. Trong một tuần riêng biệt, PIR là **90 chiếc**, đơn bán hàng hợp lệ là **70 chiếc**, tồn khả dụng đầu tuần là **10 chiếc**, scheduled receipt đã cố định là **30 chiếc**, tồn an toàn mục tiêu cuối tuần là **10 chiếc**. Giả định đơn hàng tiêu thụ PIR cùng tuần, lot size exact, không có hao hụt hoặc nguồn cung/nhu cầu khác. BOM gồm 2 RM-X và 1 RM-Y trên mỗi FG-200; công đoạn chính cần 0,25 giờ/chiếc, năng lực khả dụng 18 giờ trong tuần. Bỏ qua việc chuyển ngày giữa tuần và tồn/receipt ở cấp nguyên vật liệu.

**Yêu cầu:**

1. Tính PIR còn lại, tổng nhu cầu thành phẩm hợp lệ và lượng thành phẩm cần nhận mới.
2. Tính nhu cầu phụ thuộc gộp của RM-X, RM-Y cho lượng sản xuất mới.
3. Tính tải công suất và xác định liệu kế hoạch có vượt năng lực.
4. Nêu ít nhất ba điểm dữ liệu phải kiểm tra trên SAP nếu MD04 đưa ra lượng planned order khác kết quả tính tay.

<details>
<summary><strong>Đáp án tự đối chiếu</strong></summary>

1. PIR còn lại = 90 − 70 = **20 chiếc**; nhu cầu hợp lệ = 70 + 20 = **90 chiếc**. Lượng nhận mới = 90 + 10 − 10 − 30 = **60 chiếc**; tồn cuối = 10 + 30 + 60 − 90 = **10 chiếc**.
2. Với 60 FG-200, RM-X = 60 × 2 = **120 chiếc**; RM-Y = 60 × 1 = **60 chiếc**. Đây là nhu cầu phụ thuộc gộp, chưa phải số lượng mua.
3. Tải = 60 × 0,25 = **15 giờ**, thấp hơn 18 giờ khả dụng; còn **3 giờ** công suất theo giả định đơn giản.
4. Ví dụ kiểm tra: chiến lược lập kế hoạch và consumption period; ngày/số lượng của sales order và PIR; tồn kho và scheduled receipt có thực sự khả dụng; lot size, safety stock, lead time hoặc planning time fence; BOM và ngày hiệu lực.

</details>

## 9. Checklist khi phân tích một sai lệch thực tế

1. **Khóa phạm vi:** cùng material, plant, đơn vị tính, kỳ/ngày và phiên bản kế hoạch.
2. **Truy nguồn nhu cầu:** forecast nào đã thành PIR; sales order nào thực sự truyền yêu cầu; chiến lược nào đang dùng.
3. **Giải thích tiêu thụ:** PIR đã được đơn hàng tiêu thụ bao nhiêu, vào những ngày nào, và còn bao nhiêu nhu cầu độc lập.
4. **Giải thích nhu cầu ròng:** tồn hợp lệ, planned/scheduled receipts, safety stock, lot size và thời điểm được hệ thống xét.
5. **Truy vết xuống sản xuất và mua hàng:** planned orders, BOM, nhu cầu phụ thuộc, nguồn cung và lead time của linh kiện.
6. **Thử tính khả thi:** năng lực work center, lịch vận hành, thời gian sản xuất và cam kết giao hàng.
7. **Đối chiếu thực hiện:** production order, material documents, xác nhận sản lượng, sai lệch tiêu hao và tác động FI/CO thực tế.
8. **Ghi lại nguyên nhân gốc:** dữ liệu nguồn, cấu hình, phiên bản, thao tác hoặc thay đổi thị trường; kiểm chứng lại sau khi sửa.

Liên kết hiệu quả giữa bán hàng, dự báo và sản xuất nằm ở khả năng trả lời có bằng chứng: **nhu cầu nào được ghi nhận, nó có bị đếm hai lần không, MRP đề xuất cung ứng dựa trên điều kiện nào, và nhà máy có thực hiện đúng thời điểm với đủ vật tư và công suất hay không**. Nhìn xuyên suốt SD → PIR → MRP → PP/MM → chứng từ thực hiện giúp người làm SAP Functional tìm đúng điểm sai lệch thay vì chỉ sửa con số ở bước cuối.
