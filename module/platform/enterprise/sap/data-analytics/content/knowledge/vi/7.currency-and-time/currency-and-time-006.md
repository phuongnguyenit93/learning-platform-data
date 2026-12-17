# Chuẩn hóa đơn vị tính trước khi tính tổng và tỷ lệ

> **Trọng tâm bài học:** chuẩn hóa lượng của từng dòng chứng từ về cơ sở đo tương thích trước khi tính tổng và tỷ lệ trong chuỗi phân tích SAP. **Nguyên tắc cốt lõi:** cùng đơn vị chưa đủ để cộng hoặc chia; phải giữ đúng ngữ nghĩa, hạt, tập khóa, quyền và snapshot, đồng thời chặn công bố khi còn dòng chưa quy đổi được.

## Mục tiêu học tập

1. Phân biệt mapping mã đơn vị, quy đổi đo lường dùng chung và quy đổi phụ thuộc vật tư.
2. Thiết kế hợp đồng cho tử số, mẫu số, hạt dữ liệu và cổng chất lượng của một tỷ lệ theo lượng.
3. Tính lượng chuẩn từng dòng, tổng theo vật tư và tỷ lệ từ hai tổng thay vì trung bình tỷ lệ dòng.
4. Phát hiện lỗi đổi nhãn, nhân kế hoạch khi join, thiếu đơn vị và lookup có nhiều quy tắc.
5. Lập bằng chứng nghiệm thu từ chứng từ tới báo cáo, gồm nhánh ngoại lệ và phạm vi quyền được phép.

Một báo cáo có thể cộng đúng các chữ số nhưng trả lời sai câu hỏi nghiệp vụ: 1 tấn và 500 kilogram không phải 501 kilogram; 80 chiếc giao trên kế hoạch 10 thùng cũng chưa phải tỷ lệ giao 800%. Trong phân tích SAP, số lượng phải đi cùng đơn vị, ngữ nghĩa nghiệp vụ và hạt dữ liệu từ chứng từ tới mô hình phân tích.

Bài này tập trung vào cách đưa lượng về cơ sở so sánh hợp lệ trước khi cộng, chia và đối chiếu. Các mã hàng, chứng từ, tên cột, bảng logic và số liệu dưới đây là dữ liệu học tập tự thiết kế, không phải CDS/API chuẩn có thể gọi trực tiếp trên mọi hệ thống SAP. Việc tính lại fixture không đồng nghĩa đã chạy trên một hệ thống SAP thật.

## 1. Bắt đầu bằng câu hỏi: đang cộng thứ gì?

### 1.1. Một quantity không chỉ là một số

Có thể hình dung một lượng đo bằng bộ thông tin:

```text
Số lượng = (giá trị, đơn vị, đại lượng, đối tượng, ngữ nghĩa, thời điểm)
Ví dụ    = (600000, g, khối lượng, GẠO-A, giao xuất đã ghi sổ, kỳ đã chốt)
```

Hai dòng cùng ghi `100` có thể là 100 kg hàng đã giao, 100 chiếc hàng đặt mua hoặc 100 kg khối lượng tịnh trên hồ sơ sản phẩm. Chúng không tự trở thành cùng một measure. Đổi đơn vị chỉ giải quyết phần đơn vị; không sửa được khác biệt giữa lượng đặt, lượng xuất, lượng còn mở và lượng tồn tại một thời điểm.

| Cặp dữ liệu | Có thể cộng ngay không? | Cần làm trước |
|---|---|---|
| 100 kg gạo + 200 kg đường, cùng kỳ và phạm vi của chỉ tiêu “khối lượng giao” | Có, nếu định nghĩa chỉ tiêu cho phép tổng khối lượng nhiều hàng | Giữ khả năng drill-down theo vật tư |
| 1 t gạo + 500 kg gạo | Chưa | Đưa cả hai về kg hoặc cùng đơn vị hợp lệ khác |
| 100 kg gạo + 100 chiếc xà phòng | Không có tổng lượng vật lý chung | Tách measure/nhóm đại lượng; không tạo grand total giả |
| 100 kg khối lượng tịnh + 10 kg khối lượng bao bì | Không cho chỉ tiêu “khối lượng tịnh” | Chốt định nghĩa; chỉ cộng nếu đang tính khối lượng tổng đúng quy tắc |
| Tồn kho cuối ngày 100 kg + tồn kho cuối ngày sau 120 kg | Không cho “tồn kho hiện tại” | Chọn quy tắc thời gian, không SUM hai ảnh chụp |
| 100 kg giao + 20 kg trả lại | Tùy measure | Chọn gross hay net; định nghĩa dấu và phạm vi chứng từ |

**Nguyên tắc:** cùng đơn vị là điều kiện cần, không phải điều kiện đủ để được cộng. Quyền dữ liệu, trạng thái chứng từ, thời gian, vật tư và định nghĩa measure vẫn phải nhất quán.

### 1.2. Bốn quyết định trước khi cấu hình

1. **Đại lượng và ngữ nghĩa:** khối lượng giao, lượng sản phẩm, thể tích, diện tích, số giờ hay số chiếc? Có được gộp các sản phẩm không?
2. **Đơn vị đích:** kg, lít, giờ hay đơn vị cơ sở theo từng vật tư? Đơn vị đích dùng cho tổng và tỷ lệ nào?
3. **Nguồn quy đổi:** quy tắc đo lường dùng chung hay quan hệ phụ thuộc vật tư? Có dữ liệu lịch sử hoặc hệ số trên chứng từ cần bảo toàn không?
4. **Cổng chất lượng:** xử lý thế nào nếu thiếu đơn vị, thiếu hệ số, có nhiều hệ số hoặc phép chuyển đổi không phù hợp?

Không bắt đầu bằng việc đổi nhãn trục biểu đồ. Cần chứng minh số đã đổi nghĩa đúng trước khi đổi cách hiển thị.

## 2. Phân biệt ba loại chuẩn hóa

### 2.1. Chuẩn hóa mã không phải quy đổi giá trị

Một hệ thống nguồn có thể xuất mã nội bộ, mã ISO hoặc tên đơn vị đã dịch. Nhãn “KG”, “kg” và “kilogram” có thể cùng nói về kilogram trong một hợp đồng tích hợp đã xác nhận, nhưng không được suy tất cả chuỗi gần giống đều tương đương.

Hồ sơ mapping nên giữ:

| Thuộc tính | Ý nghĩa |
|---|---|
| SourceSystem, SourceUnitCode | Mã nhận đúng như nguồn gửi |
| CodeScheme, Language | Cơ chế mã và ngôn ngữ nếu liên quan |
| CanonicalUnit | Mã chuẩn trong lớp tích hợp đã chọn |
| MappingVersion | Phiên bản mapping để tái lập |
| MappingStatus | Hợp lệ, chưa biết hoặc mâu thuẫn |

Ví dụ “ton” không đủ để tự chọn tấn mét nếu nguồn chưa xác nhận. Không chữa bằng cách viết hoa tất cả rồi mặc định `TON = t`. Trong bài, `g`, `kg`, `t` là nhãn rõ nghĩa: gram, kilogram, tấn mét; khi triển khai phải ánh xạ sang mã thực tế của hệ thống.

### 2.2. Quy đổi đo lường dùng chung

Với khối lượng trong fixture:

```text
1 kg = 1000 g
1 t  = 1000 kg
q_kg = q_g / 1000
q_kg = q_t × 1000
```

Hệ số không phụ thuộc gạo hay đường. Tuy nhiên, hệ thống thực thi cần có mã đơn vị và dữ liệu quy đổi hợp lệ. Việc hai cột đều là số thập phân không khiến chúng tự có quan hệ chuyển đổi.

Không suy rộng công thức nhân hệ số đơn giản sang mọi đại lượng. Chuyển đổi nhiệt độ có thể có thành phần cộng; tổng nhiệt độ thường cũng không có ý nghĩa như tổng khối lượng. Bài chỉ sử dụng các phép quy đổi khối lượng tuyến tính đã xác định.

### 2.3. Quy đổi phụ thuộc vật tư hoặc điều kiện kinh doanh

`1 thùng = 12 chiếc` có thể đúng với hàng X nhưng không đúng với hàng Y. Quan hệ giữa chiếc và kilogram có thể phụ thuộc trọng lượng của từng vật tư, thậm chí biến động thực tế trong một số quy trình.

Trong SAP, phân biệt đơn vị cơ sở và đơn vị thay thế của vật tư; quan hệ với đơn vị cơ sở được quản lý trong dữ liệu chủ phù hợp. Không tạo một quy tắc toàn cục “thùng luôn bằng 12 chiếc” chỉ để làm báo cáo chạy được.

| Tình huống | Cách chọn cơ sở chuyển đổi |
|---|---|
| g → kg, cùng khối lượng | Quy tắc đơn vị đo lường dùng chung của môi trường |
| Thùng hàng X → chiếc hàng X | Quan hệ đơn vị của đúng vật tư và ngữ cảnh hợp lệ |
| Chiếc → kg | Chỉ làm khi có quan hệ sản phẩm/quy trình được chấp thuận; không đoán |
| Lít → kg | Không đổi bằng việc sửa đơn vị; cần quan hệ vật lý phù hợp, ví dụ mật độ và điều kiện có căn cứ |
| Hai đơn vị cơ sở khác nhau giữa các vật tư | Có thể giữ tổng theo từng nhóm; không ép mọi vật tư về một đơn vị giả |

Bài kế tiếp có thể đi sâu vào đóng gói. Ở đây, yêu cầu quan trọng là chọn đúng họ quy đổi và biết khi nào phải chặn tổng.

## 3. Hợp đồng chỉ tiêu phải giữ cả tử số lẫn mẫu số

### 3.1. Hợp đồng cho ví dụ giao hàng

Doanh nghiệp muốn biết **tỷ lệ đáp ứng theo khối lượng của các dòng đơn có lịch giao ngày 16/12/2026**. Đây là tỷ lệ theo khối lượng, không phải tỷ lệ số đơn hoàn tất hay tỷ lệ đúng hạn.

| Thành phần | Quy ước của bài |
|---|---|
| Công ty, kho | 1000, W01; người thử được đọc toàn bộ phạm vi này |
| Đơn hàng | Các dòng đã duyệt có lịch giao ngày 16/12/2026 |
| Snapshot | 08:00 ngày 17/12/2026, Asia/Ho_Chi_Minh; kế hoạch và giao cùng phiên dữ liệu S01 |
| Kế hoạch | Lượng đã chốt cho từng dòng đơn; chỉ cộng một lần mỗi dòng |
| Thực giao | Các dòng xuất giao đã ghi sổ trước mốc chốt, tham chiếu về các dòng đơn trong tập kế hoạch |
| Dấu | Lượng giao dương; không có trả hàng trong baseline |
| Hủy/nháp | Không được tính; bảo toàn trạng thái để giải thích dòng bị loại |
| Phạm vi đại lượng | Chỉ khối lượng; các sản phẩm trong baseline đều được phép cộng khối lượng |
| Đơn vị chuẩn | kg cho cả kế hoạch và thực giao |
| Tỷ lệ | SUM(thực giao kg) / SUM(kế hoạch kg) × 100, sau kiểm tra đầy đủ |
| Giá trị lớn hơn 100% | Được giữ nếu có giao vượt; không tự cắt ở 100% |
| Mẫu số bằng 0 | Không tính tỷ lệ; hiện trạng thái không xác định theo chính sách |
| Chất lượng | Một dòng cần tính mà quy đổi lỗi thì chặn công bố tổng chính thức của phạm vi đó |

Các điều kiện ngày ở đây là quy tắc của tình huống, không phải khẳng định mọi KPI giao hàng SAP đều tính như vậy. Nếu doanh nghiệp muốn “khối lượng giao trong ngày”, tập chứng từ và mẫu số có thể khác.

### 3.2. Vì sao không lấy trung bình tỷ lệ dòng?

Đặt `A_i` là thực giao kg, `P_i` là kế hoạch kg của dòng đơn i:

```text
Tỷ lệ dòng i = A_i / P_i
Tỷ lệ tổng  = SUM(A_i) / SUM(P_i)
```

`AVG(A_i / P_i)` chỉ cho trung bình không trọng số của các tỷ lệ dòng. Nó trả lời một câu hỏi khác; dòng kế hoạch 2000 kg bị cho cùng trọng số với dòng 200 kg. Tỷ lệ tổng theo khối lượng tương đương bình quân tỷ lệ dòng theo trọng số kế hoạch, khi các mẫu số phù hợp và khác 0.

Cũng không được cộng tỷ lệ phần trăm của các dòng. Quy tắc cộng thuộc về các lượng đo phù hợp; tỷ lệ được tính lại ở mức tổng đang xem.

### 3.3. Hai tầng hạt dữ liệu

- Kế hoạch: một dòng cho mỗi khóa dòng đơn.
- Giao: một dòng cho mỗi khóa dòng chứng từ giao; nhiều dòng có thể cùng tham chiếu một dòng đơn.

Nếu join trực tiếp kế hoạch với từng lần giao rồi cộng lại kế hoạch, mẫu số bị nhân. Việc mọi giá trị đã thành kg không chữa được lỗi hạt này. Phải tổng hợp giao về dòng đơn trước khi ghép với kế hoạch hoặc dùng mô hình quan hệ đo lường bảo toàn hai hạt đúng cách.

## 4. Ví dụ hoàn chỉnh: từ chứng từ hỗn hợp đơn vị tới tổng và tỷ lệ

### 4.1. Tập kế hoạch đã chốt

Tất cả dòng dưới đây thuộc công ty 1000, kho W01, ngày giao theo lịch 16/12/2026, snapshot S01. Khóa đơn trong bảng là mã rút gọn phục vụ bài học; bản triển khai phải giữ đầy đủ hệ thống nguồn, tổ chức và các phần khóa thực tế.

| Dòng đơn | Vật tư | Lượng kế hoạch nguồn | Đơn vị nguồn | Phép đổi sang kg | Kế hoạch kg |
|---|---|---:|---|---|---:|
| A01 | GẠO-A | 2 | t | 2 × 1000 | 2000 |
| A02 | ĐƯỜNG-B | 500000 | g | 500000 / 1000 | 500 |
| A03 | GẠO-A | 300 | kg | Giữ nguyên | 300 |
| A04 | ĐƯỜNG-B | 0,2 | t | 0,2 × 1000 | 200 |
| **Tổng** | | | | | **3000** |

Không cộng cột lượng nguồn thành `500302,2` rồi gắn nhãn kg. Cột này chứa nhiều đơn vị; phép cộng chữ số đó không đại diện một lượng đo có nghĩa.

### 4.2. Tập giao đã ghi sổ

Bảy dòng D01–D07 là toàn bộ tập giao hợp lệ thuộc các dòng đơn trên tại S01. Mọi số trong ví dụ được chọn để phép đổi chính xác, chưa có tranh luận làm tròn.

| Dòng giao | Tham chiếu dòng đơn | Lượng giao nguồn | Đơn vị nguồn | Phép đổi sang kg | Thực giao kg |
|---|---|---:|---|---|---:|
| D01 | A01 | 1,2 | t | 1,2 × 1000 | 1200 |
| D02 | A01 | 600000 | g | 600000 / 1000 | 600 |
| D03 | A02 | 0,15 | t | 0,15 × 1000 | 150 |
| D04 | A02 | 100 | kg | Giữ nguyên | 100 |
| D05 | A03 | 100000 | g | 100000 / 1000 | 100 |
| D06 | A03 | 140 | kg | Giữ nguyên | 140 |
| D07 | A04 | 160 | kg | Giữ nguyên | 160 |
| **Tổng** | | | | | **2450** |

Ba dòng ngoài tập chuẩn, dùng để thử bộ lọc, **không** cộng vào D01–D07:

| Dòng | Dữ kiện | Kết quả mong đợi |
|---|---|---|
| X01 | A04, 0,02 t, chứng từ bị hủy | Loại vì trạng thái; không cộng thêm 20 kg |
| X02 | A02, 25000 g, chứng từ nháp | Loại vì chưa ghi sổ; không cộng thêm 25 kg |
| X03 | Đơn A99 của công ty 2000, 1000 kg | Không thuộc phạm vi và không được trả dữ liệu ngoài quyền |

Ghi lý do loại trong bằng chứng của người được phép xem; không đưa khóa hay số tiền/lượng ngoài quyền vào thông báo cho người dùng runtime chỉ được xem công ty 1000.

### 4.3. Tổng hợp về hạt dòng đơn trước khi chia

| Dòng đơn | Kế hoạch kg | Các dòng giao hợp lệ | Thực giao kg | Tỷ lệ dòng |
|---|---:|---|---:|---:|
| A01 | 2000 | D01, D02 | 1800 | 90% |
| A02 | 500 | D03, D04 | 250 | 50% |
| A03 | 300 | D05, D06 | 240 | 80% |
| A04 | 200 | D07 | 160 | 80% |
| **Tổng** | **3000** | **7 dòng giao** | **2450** | **81,6667%** |

```text
Kế hoạch = 2000 + 500 + 300 + 200 = 3000 kg
Thực giao = 1200 + 600 + 150 + 100 + 100 + 140 + 160 = 2450 kg
Tỷ lệ tổng = 2450 / 3000 × 100 = 81,666666…%
Hiển thị 2 chữ số thập phân: 81,67%

Trung bình tỷ lệ dòng = (90 + 50 + 80 + 80) / 4 = 75%
75% không phải tỷ lệ đáp ứng theo khối lượng của tập này.
```

Theo vật tư, GẠO-A có kế hoạch 2300 kg và giao 2040 kg; ĐƯỜNG-B có kế hoạch 700 kg và giao 410 kg. Hai cặp cộng lại đúng 3000 và 2450. Khi lọc vật tư, tính lại tỷ lệ từ hai lượng của vật tư đó, không phân bổ tỷ lệ tổng 81,67% cho mọi hàng.

### 4.4. Bẫy join khiến đơn vị đúng mà tỷ lệ vẫn sai

Join một dòng kế hoạch A01 tới hai dòng D01/D02 làm 2000 kg xuất hiện hai lần. A02 và A03 cũng có hai lần giao; A04 có một lần. Nếu cộng mẫu số sau join thô:

```text
Kế hoạch bị nhân = 2000×2 + 500×2 + 300×2 + 200×1 = 5800 kg
Tỷ lệ sai = 2450 / 5800 × 100 ≈ 42,24%
```

Không dùng `SUM(DISTINCT PlannedKg)` để chữa. Nếu hai dòng đơn khác nhau cùng có kế hoạch 200 kg, DISTINCT trên giá trị sẽ làm mất một kế hoạch hợp lệ. Khử trùng và tổng hợp phải dựa vào đúng khóa và hạt, không dựa vào số đo trùng nhau.

### 4.5. Hồ sơ đầu ra có thể bàn giao

Một bản nghiệm thu dữ liệu mẫu nên gồm:

1. Hợp đồng chỉ tiêu và phạm vi S01, kèm danh tính/phạm vi quyền thử nghiệm.
2. Mapping đơn vị nguồn tới mã chuẩn và quy tắc g↔kg↔t được sử dụng.
3. Bốn khóa dòng kế hoạch, bảy khóa dòng giao và liên kết tham chiếu.
4. Bảng nguồn–đích của từng dòng với lượng nguồn, đơn vị nguồn, lượng chuẩn và trạng thái quy đổi.
5. Kết quả 3000 kg, 2450 kg, 81,666666…%, cùng giá trị hiển thị 81,67%.
6. Bằng chứng X01/X02 bị loại đúng và X03 không lộ ngoài quyền.
7. Các ca lỗi độc lập ở mục 7, kết luận và người xử lý khi chưa đạt.

Bốn lựa chọn thiết kế có lý do rõ ràng: dùng kg để bảo toàn đơn vị chung của chỉ tiêu khối lượng; giữ giá trị nguồn để truy vết; gom giao theo dòng đơn để không nhân kế hoạch; công bố trạng thái chất lượng bên cạnh con số để một tổng thiếu dòng không giả thành tổng hợp lệ.

**Ngoại lệ mẫu:** nếu D02 thiếu đơn vị, không đổi 600000 thành kg, cũng không bỏ dòng rồi công bố 1850 kg như tổng đầy đủ. Kết quả phạm vi S01 phải bị đánh dấu chưa đủ cơ sở; hồ sơ lỗi giữ đúng D02 ở nơi người xử lý được phép xem. Sau khi sửa về g và chạy lại cùng snapshot/phiên bản dữ liệu phù hợp, mới khôi phục 2450 kg và 81,67%.

### 4.6. Phiếu nghiệm thu đầu-cuối đã điền cho S01

**Phiếu học tập UNIT-S01:** phạm vi công ty 1000/W01, các dòng đơn có lịch giao 16/12/2026, snapshot 08:00 ngày 17/12/2026 Asia/Ho_Chi_Minh. Người thử có quyền toàn bộ phạm vi này; quy tắc khối lượng `MASS_V1` dùng g/1000 và t×1000 để đưa về kg. Bản bàn giao giữ nguyên bảng nguồn ở mục 4.1–4.2, bảng đối chiếu ở mục 4.3 và hợp đồng mục 3, không chỉ giữ ảnh chụp KPI.

| Cổng | Given — đầu vào | When — thao tác | Then — kết quả bắt buộc và quyết định minh họa |
|---|---|---|---|
| G1. Đủ khóa và đúng phạm vi | A01–A04, D01–D07 tại S01 | Đối chiếu khóa và trạng thái nguồn | 4 khóa kế hoạch, 7 khóa giao duy nhất; X01/X02 bị loại; không có X03 trong đầu ra người thử; PASS dữ liệu mẫu |
| G2. Đúng phép đổi | Các lượng và đơn vị nguồn còn nguyên | Áp dụng MASS_V1 cho từng dòng | D01 = 1200, D02 = 600, D03 = 150, D04 = 100, D05 = 100, D06 = 140, D07 = 160 kg; PASS khi từng khóa khớp, không chỉ tổng |
| G3. Giữ hạt kế hoạch | Bảy dòng giao tham chiếu bốn dòng đơn | Gom giao về dòng đơn rồi ghép kế hoạch | Bảng mục 4.3 có 4 dòng; kế hoạch 3000 kg, giao 2450 kg; không có mẫu số 5800; PASS |
| G4. Tính và trình bày tỷ lệ | Hai tổng đã qua kiểm tra đầy đủ | Chia 2450/3000 rồi định dạng | Giá trị gốc 81,666666…%, hiển thị 81,67%; không dùng 75%; PASS |
| G5. Đổi phạm vi có kiểm soát | Chỉ chọn GẠO-A | Tính lại cả hai lượng và tỷ lệ | 2300 kg, 2040 kg, khoảng 88,695652%; không sao chép tỷ lệ toàn bộ; PASS |
| G6. Thiếu đơn vị, ca độc lập | Trở lại baseline rồi chỉ bỏ unit D02 | Chạy kiểm tra trước công bố | Phát hiện 1 dòng lỗi; 1850 kg chỉ là phần đã tính được, không công bố như tổng đầy đủ hoặc KPI 61,67%; PASS hành vi chặn, dữ liệu chưa đủ điều kiện công bố |
| G7. Khôi phục và tải lại | D02 được sửa về g theo quy trình, snapshot/phiên bản sửa có thể truy vết | Chạy lại đủ cổng và kiểm tra không nhân khóa | Có lại 4/7 khóa, 3000/2450 kg và 81,67%; chỉ chấp nhận khi số dòng, lượng từng khóa và trạng thái đều đúng |

Đây là kết quả tính và quyết định **minh họa trên fixture**, không phải biên bản đã chạy CDS, Datasphere hay SAC. Khi thực thi thật, người nghiệm thu ghi phiên bản mô hình, mapping mã, danh tính, mốc dữ liệu và quan sát thực tế ở từng cổng; không sao chép sẵn chữ PASS. Nếu dịch vụ không đọc được dữ liệu thì ghi chưa chạy được và xử lý lỗi kết nối/quyền theo đúng phạm vi, không tính đó là ca “chưa giao = 0” hay tự cấp quyền rộng hơn.

## 5. Mô hình hóa đường đi của lượng chuẩn

### 5.1. Giữ nguồn, giá trị chuẩn và bằng chứng quy đổi

Không ghi đè lượng nguồn bằng lượng chuẩn. Một cấu trúc logic tối thiểu cho dòng giao gồm:

| Trường logic | Ví dụ | Vai trò |
|---|---|---|
| SourceKey | D02 với khóa đầy đủ ở hệ thống thực | Đối chiếu không trùng/mất dòng |
| OrderItemKey | A01 | Ghép về đúng dòng kế hoạch |
| SourceQuantity | 600000 | Giá trị nguồn nguyên bản |
| SourceUnit | g | Đơn vị đi cùng giá trị nguồn |
| CanonicalSourceUnit | Mã chuẩn tương ứng gram | Sau mapping mã có kiểm soát |
| TargetUnit | kg | Đơn vị đích của measure |
| NormalizedQuantity | 600 | Giá trị chuẩn nếu thành công |
| ConversionRuleVersion | MASS_V1 | Phiên bản dữ liệu/quy tắc có thể truy vết |
| ConversionStatus | OK | Phân biệt thành công với thiếu đơn vị, thiếu quy tắc, sai đại lượng |
| SourceSnapshot | S01 | Mốc dữ liệu cho đối chiếu |

Nếu quy đổi theo vật tư, bổ sung khóa vật tư cùng các thuộc tính/phạm vi lựa chọn hệ số cần thiết. Quan hệ lookup phải trả đúng một quy tắc cho mỗi dòng cần tính. Không biến lookup không có kết quả thành hệ số 1; cũng không để hai quy tắc hợp lệ đồng thời nhân đôi dòng fact.

```mermaid
flowchart TD
    A["Chứng từ và lượng nguồn"] --> B["Kiểm tra khóa cùng phạm vi"]
    B --> C["Chuẩn hóa mã đơn vị"]
    C --> D{"Đại lượng và quy tắc hợp lệ?"}
    D -- Không --> E["Ghi lỗi và chặn công bố"]
    D -- Có --> F["Quy đổi từng dòng về đơn vị đích"]
    F --> G["Đối chiếu số dòng và tập khóa"]
    G --> H["Tổng hợp giao về dòng đơn"]
    H --> I["Ghép kế hoạch không nhân bản"]
    I --> J["Kiểm tra tổng và mẫu số"]
    J --> K["Công bố lượng và tỷ lệ"]
```

### 5.2. Thứ tự xử lý logic

Đây là mã giả, không phải hàm SQL/CDS có sẵn để triển khai nguyên xi:

```text
Chọn tập kế hoạch theo hợp đồng + quyền + snapshot.
Chuẩn hóa mã và lượng kế hoạch theo từng dòng.
Chọn giao đã ghi sổ thuộc tập đơn tại cùng snapshot.
Chuẩn hóa mã và lượng giao theo từng dòng.

Nếu một dòng cần tính không quy đổi được:
    ghi trạng thái lỗi, khóa truy vết và phạm vi chịu ảnh hưởng;
    không công bố tổng/tỷ lệ như dữ liệu đầy đủ.

Kiểm tra tính duy nhất của khóa và cardinality sau lookup.
Gom giao chuẩn theo khóa dòng đơn.
Ghép với kế hoạch chuẩn một lần trên mỗi dòng đơn.
Cộng hai lượng theo đúng nhóm nghiệp vụ.
Chia tổng thực giao cho tổng kế hoạch nếu mẫu số hợp lệ.
Định dạng hiển thị sau cùng; giữ giá trị chuẩn có độ chính xác phù hợp.
```

Với một dòng kế hoạch hợp lệ không có giao, có thể dùng 0 cho thực giao **chỉ sau khi** chứng minh tập giao đầy đủ và thực sự không có chứng từ thỏa điều kiện. Đó là tình trạng “chưa giao”, khác với không tải được dữ liệu, không được đọc dữ liệu hoặc một dòng giao bị lỗi quy đổi.

### 5.3. Không nhất thiết phải nhân trước khi cộng mọi lần

Nếu một nhóm chắc chắn cùng đơn vị, cùng quy tắc tuyến tính, cùng hệ số và cùng hạt nghiệp vụ cho phép, có thể tổng hợp nhóm rồi quy đổi để tối ưu mà vẫn tương đương số học. Nhưng phải chứng minh điều kiện này, gồm quy tắc làm tròn.

Không gom chung “tất cả thùng” rồi tìm một hệ số vật tư; lúc đó thông tin cần để chọn hệ số đã mất. Thiết kế mặc định dễ kiểm chứng là chuẩn hóa tại hạt còn đủ ngữ cảnh, rồi tổng hợp. Tối ưu chỉ thực hiện sau khi có kiểm thử tương đương tập dòng và số liệu.

## 6. Ánh xạ vào các lớp SAP mà không nhầm khả năng sản phẩm

### 6.1. Từ S/4HANA và CDS

Trước tiên tìm đúng lượng và đơn vị trong nguồn được hỗ trợ: lượng theo đơn vị chứng từ, lượng theo đơn vị cơ sở và lượng mở có thể là các cột khác nhau. Nếu nguồn đã cung cấp lượng cơ sở phù hợp, cân nhắc sử dụng cùng trường đơn vị cơ sở và kiểm chứng từ chứng từ. Không quy đổi lần hai vì thấy đơn vị trên giao diện khác cách hiển thị của báo cáo.

Trong CDS, liên kết một quantity với trường đơn vị bằng annotation ngữ nghĩa không đồng nghĩa đã biến đổi giá trị. Tên measure “QuantityKg” và nhãn “kg” cũng không thay thế phép chuyển đổi thực tế.

ABAP CDS có `unit_conversion` cho quy đổi theo quy tắc đơn vị của môi trường. Mẫu biểu thức dưới đây chỉ minh họa cách gắn giá trị chuyển đổi với đơn vị đích; các trường, tham số và nguồn phải được khai báo phù hợp với release thực tế:

```abap
@Semantics.quantity.unitOfMeasure: 'TargetUnit'
unit_conversion(
  quantity       => DeliveryQuantity,
  source_unit    => DeliveryUnit,
  target_unit    => $parameters.p_target_unit,
  error_handling => 'SET_TO_NULL'
) as DeliveryQuantityNormalized,
$parameters.p_target_unit as TargetUnit
```

`p_target_unit` phải nhận mã nội bộ hợp lệ của kilogram trong môi trường được kiểm chứng; bài không mặc định nhãn hiển thị `kg` là mã truyền trực tiếp được ở mọi API.

Tài liệu SAP mô tả `unit_conversion` dựa trên quy tắc CUNI/T006 và có các cách xử lý lỗi như dừng, trả null hoặc giữ giá trị nguồn. Hàm này không có đầu vào vật tư trong mẫu chữ ký nêu trên; đừng mặc định nó tự tìm hệ số đóng gói theo vật tư. Với lượng thay thế phụ thuộc vật tư, cần dùng lượng cơ sở/quan hệ được hỗ trợ đã kiểm chứng cho trường hợp đó.

**Rủi ro quan trọng:** nếu giữ giá trị chưa đổi mà gắn đơn vị đích kg, lỗi đã trở thành sai dữ liệu. Nếu trả null rồi SUM bỏ qua null, tổng có thể nhìn hoàn toàn bình thường dù thiếu lượng. Chọn cơ chế phù hợp nhưng luôn có kiểm tra trạng thái và số dòng lỗi; `SET_TO_NULL` riêng lẻ không phải giải pháp chất lượng đầy đủ.

Ví dụ không yêu cầu tắt kiểm soát truy cập. Quyền đọc nguồn và đối tượng dữ liệu phải được thiết kế theo phạm vi triển khai, không sao chép annotation bảo mật từ một demo để đưa vào production.

### 6.2. SAP Datasphere

Giữ ngữ nghĩa quantity–unit khi mô hình hóa fact và measure. SAP Datasphere có cấu hình semantic type cho lượng/đơn vị và conversion measure dành cho đơn vị; cần kiểm tra loại mô hình, nguồn measure, dữ liệu quy đổi và lựa chọn đơn vị đích của phiên bản đang dùng.

Trình tự thực hành phù hợp với fixture:

1. Xem trước dòng nguồn và xác nhận cặp giá trị–đơn vị còn nguyên.
2. Thiết kế lượng chuẩn hoặc conversion measure theo đường được hỗ trợ.
3. Kiểm tra từng dòng D01–D07, không chỉ grand total.
4. Xác minh quan hệ dữ liệu chủ không làm tăng số dòng fact.
5. Mô hình hóa hai measure cộng được: PlannedMassKg và DeliveredMassKg.
6. Tạo tỷ lệ ở lớp tính toán đúng thứ tự tổng hợp; kiểm tra cả mức toàn bộ, vật tư và dòng đơn.
7. Thử thiếu mã đơn vị, thiếu quy tắc và quyền giới hạn trước khi xuất bản tiêu thụ.

Tên measure ở đây là thiết kế logic của bài. Một biểu thức chia đúng trong data preview chưa chứng minh sẽ đúng trong mọi engine tiêu thụ; phải kiểm tra thứ tự tính và aggregation của đường thực tế.

### 6.3. SAP BW/4HANA và analytical query

Phân biệt chuyển đổi trong luồng chuẩn bị dữ liệu với chuyển đổi khi truy vấn, và ghi rõ quantity nào là nguồn so sánh. Với cơ chế quy đổi theo đặc tính/vật tư, bảo toàn các thuộc tính cần để chọn quy tắc; không gom mất vật tư rồi mới yêu cầu đổi đơn vị phụ thuộc vật tư.

Ở analytical query, tỷ lệ thường cần công thức từ các toán hạng đã tổng hợp theo nhóm hiện tại. Tài liệu ABAP Analytics mô tả calculated measure với `#FORMULA` theo hướng tổng hợp toán hạng trước rồi tính công thức. Không suy mọi phép chia viết trong SQL view đều có hành vi đó: phép chia ở từng dòng rồi SUM sẽ cho kết quả khác.

Nếu dùng exception aggregation hay một cơ chế quantity conversion cụ thể, cần kiểm chứng với đúng mô hình và engine, không chỉ dựa vào tên annotation. Các yêu cầu này áp dụng cho cả kiểm thử Data Preview và kết quả đến công cụ báo cáo.

### 6.4. SAP Analytics Cloud

SAC có khả năng unit conversion trong loại mô hình được hỗ trợ; tài liệu chỉ rõ đơn vị nguồn–đích phải thuộc cùng unit group và không hỗ trợ tính năng này trong account model được mô tả. Kiểm tra loại mô hình và phiên bản thay vì cho rằng mọi story đều có cùng chức năng.

Khi tiêu thụ dữ liệu đã chuẩn hóa ở phía nguồn, tránh thêm một bước quy đổi nữa chỉ để đạt nhãn mong muốn. Khi quy đổi tại SAC, phải thử giá trị, đơn vị, tổng và tỷ lệ theo đúng đường kết nối, không chỉ thử cách định dạng.

Scale “nghìn”, số chữ số thập phân và hậu tố là cách trình bày. Nếu lưu 2450 kg, có thể hiển thị 2,45 nghìn kg nếu nhãn rõ. Nếu thực sự trình bày 2,45 t, lớp biểu diễn phải đổi giá trị theo hệ số 1000 và công bố đúng đơn vị t; không chỉ sửa metadata kg thành t trong khi giá trị vẫn là 2450. Cần giữ rõ cơ sở kg dùng trong phép tính và cơ sở t dùng khi trình bày để không quy đổi lần hai.

## 7. Bộ ca kiểm thử làm lộ sai đơn vị và sai tỷ lệ

Các ca dưới đây **độc lập**. Mỗi ca bắt đầu lại từ fixture S01, không cộng chồng thay đổi của ca trước.

| Ca | Thay đổi hoặc thao tác | Kết quả mong đợi và lý do |
|---|---|---|
| T01 | Tập chuẩn D01–D07 | 4 dòng kế hoạch, 7 dòng giao; 3000 kg, 2450 kg, 81,666666…% |
| T02 | D02 vẫn 600000 g nhưng chỉ đổi nhãn kg, không đổi giá trị | FAIL; D02 phải là 600 kg, không phải 600000 kg |
| T03 | Bỏ đơn vị của D02 | Chặn tổng chính thức; không tự gán kg hoặc bỏ dòng rồi hiện 1850 kg như đầy đủ |
| T04 | Đổi D03 sang 150 kg, giữ cùng nghiệp vụ | Tổng và tỷ lệ không đổi; bằng chứng nguồn khác nhưng lượng chuẩn vẫn 150 kg |
| T05 | Lookup của D03 trả hai quy tắc | FAIL cardinality; không chấp nhận dòng D03 thành hai dòng dù một phép cộng tình cờ khớp |
| T06 | Join kế hoạch thẳng vào 7 dòng giao | Phát hiện kế hoạch 5800 kg; không công bố tỷ lệ sai khoảng 42,24% |
| T07 | Lấy trung bình 4 tỷ lệ dòng | Nhận 75% nhưng phải FAIL cho định nghĩa tỷ lệ khối lượng; đúng là 81,666666…% |
| T08 | Chỉ lọc GẠO-A | Kế hoạch 2300 kg, giao 2040 kg, tỷ lệ khoảng 88,695652% |
| T09 | Chỉ lọc ĐƯỜNG-B | Kế hoạch 700 kg, giao 410 kg, tỷ lệ khoảng 58,571429% |
| T10 | Thêm X01 và X02 vào dữ liệu đầu vào | Hai dòng bị loại; tổng hợp lệ vẫn 2450 kg; không thành 2495 kg |
| T11 | Người chỉ được xem công ty 1000 gọi đường dữ liệu có X03 | Không trả khóa/lượng X03; dữ liệu ngoài quyền không được lộ qua chi tiết, tổng hoặc export |
| T12 | Thay đơn vị D07 bằng lít, không có quan hệ lít–kg được duyệt | Chặn quy đổi/tổng phạm vi; không tự dùng hệ số 1 |
| T13 | Giả sử có dòng kế hoạch A05 = 100 kg nhưng không có giao, tập giao đầy đủ được xác nhận | Tổng kế hoạch 3100 kg, giao 2450 kg, tỷ lệ khoảng 79,032258%; 0 giao hợp lệ khác lỗi tải |
| T14 | Thay kế hoạch A04 bằng 0, vẫn có D07 = 160 kg | Tổng kế hoạch 2800 kg, giao 2450 kg; tỷ lệ tổng 87,5% nếu chính sách cho phép lượng này trong tổng; tỷ lệ riêng A04 không xác định và phải cảnh báo giao không kế hoạch |
| T15 | Đổi riêng trạng thái D07 thành bị hủy | D07 bị loại, giao 2290 kg, kế hoạch 3000 kg, tỷ lệ khoảng 76,333333% |
| T16 | Tải lại nguyên tập S01 | Không nhân đôi khóa; vẫn 4/7 dòng cùng các số chuẩn |

Ở T14, không mặc định quyết định nghiệp vụ chỉ từ công thức: nếu chính sách yêu cầu mọi dòng phải có kế hoạch dương, phạm vi đó phải bị chặn thay vì xuất bản 87,5%. Bài minh họa sự khác nhau giữa mẫu số tổng còn hợp lệ về toán học và ngoại lệ của từng dòng cần được phê duyệt.

Kiểm tra không chỉ số cuối. Một lỗi làm tăng và một lỗi làm giảm lượng có thể triệt tiêu nhau; so thêm số khóa, tổng theo đơn vị nguồn, vật tư và lượng chuẩn từng khóa. Phạm vi quyền khác nhau có thể cho tổng khác nhau một cách đúng đắn; không cấp thêm quyền để ép hai con số khớp.

## 8. Xử lý số âm, số không và độ chính xác

### 8.1. Số âm phải gắn với nghiệp vụ

Không đổi mọi quantity về trị tuyệt đối. Với chỉ tiêu giao net, dòng trả lại hoặc đảo có thể mang dấu âm theo thiết kế nguồn và quy tắc đã xác nhận. Với chỉ tiêu gross, có thể cần tập chứng từ khác. Không áp quy tắc dấu của fixture dương sang tất cả movement type hay tất cả nguồn SAP.

Ví dụ độc lập: giao 200 kg và trả lại 20 kg. Nếu hợp đồng là giao net và nguồn đã chuẩn dấu, lượng net là 180 kg. Nếu hợp đồng là giao gross, lượng giao là 200 kg và trả lại là measure riêng. Cả hai có thể hợp lệ nhưng không được trộn vào cùng tên chỉ tiêu mà không thông báo.

### 8.2. Số 0 không thay thế trạng thái chưa biết

- Nguồn xác nhận quantity = 0 với đơn vị hợp lệ: giá trị đo bằng 0.
- Không có dòng giao sau khi xác minh tải đầy đủ: có thể biểu diễn chưa giao bằng 0 trong mô hình kế hoạch phù hợp.
- Có dòng nhưng quantity null: dữ liệu thiếu, không tự gán 0.
- Quantity có nhưng unit null: chưa đủ cơ sở chuyển đổi.
- Mẫu số bằng 0: không có tỷ lệ hữu hạn để hiển thị theo công thức này.
- Nguồn lỗi hoặc quyền không cho đọc: không kết luận giao bằng 0.

Hồ sơ giao diện nên thể hiện trạng thái “chưa đủ dữ liệu”, “không có kế hoạch”, hoặc “không có dữ liệu trong phạm vi được phép” theo chính sách được duyệt, tránh tiết lộ rằng bên ngoài quyền có chứng từ cụ thể.

### 8.3. Chốt độ chính xác trước khi đối chiếu

Giữ đủ độ chính xác trong lượng chuẩn và phép chia, làm tròn hiển thị sau cùng theo hợp đồng. Nếu bắt buộc lượng chứng từ phải làm tròn theo một nấc nghiệp vụ, phải ghi rõ và giữ cầu nối sai lệch; không biến một quy tắc hiển thị thành quy tắc ghi nhận lượng.

Không dùng dung sai để che sai đơn vị. Sai lệch hàng nghìn lần do g→kg không thể coi là “chênh làm tròn”. Đối chiếu giá trị chưa định dạng, đơn vị, số dòng và tập khóa trước khi bàn tới dung sai rất nhỏ.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Đổi nhãn nhưng không đổi giá trị | Số đúng kiểu dữ liệu nhưng sai lượng vật lý | Giữ nguồn; so từng dòng trước–sau, ví dụ D02 600000 g → 600 kg |
| SUM số nguồn hỗn hợp | Tổng không có đơn vị nghĩa được | Chuẩn hóa tại hạt còn đủ ngữ cảnh hoặc tách theo đơn vị |
| Cộng kg với chiếc | Grand total vô nghĩa | Tách measure/nhóm đại lượng; chỉ quy đổi khi có quan hệ hợp lệ |
| Dùng một hệ số thùng cho mọi vật tư | Sai kế hoạch hoặc thực giao theo sản phẩm | Lookup đúng vật tư/ngữ cảnh, đúng một quy tắc mỗi dòng |
| Giữ giá trị chưa quy đổi khi lỗi rồi gắn unit đích | Sai lượng bị ngụy trang thành dữ liệu sạch | Không công bố kết quả lỗi; giữ unit nguồn và trạng thái riêng |
| Null bị bỏ qua trong SUM | Tổng thiếu nhưng trông hợp lệ | Kiểm tra lỗi/độ đầy đủ trước khi công bố, không chỉ SUM |
| Chuẩn hóa chỉ tử số | Tỷ lệ sai quy mô | Đưa cả hai lượng về cơ sở tương thích, cùng ngữ nghĩa |
| AVG tỷ lệ dòng cho KPI khối lượng | Kết quả 75% thay cho 81,666666…% | Chia tổng lượng chuẩn theo nhóm đang xem |
| Join hai hạt rồi SUM mẫu số | Kế hoạch tăng thành 5800 kg | Gom giao theo dòng đơn trước khi ghép; kiểm tra khóa |
| SUM DISTINCT theo giá trị kế hoạch | Mất dòng hợp lệ có cùng số đo | Khử trùng theo khóa và phiên bản dữ liệu, không theo số |
| Quy đổi lại lượng đã là base quantity | Lượng bị nhân/chia lần hai | Truy rõ measure nguồn và unit đi kèm; đặt tên phân biệt |
| Dùng snapshot/quyền khác giữa hai lượng | Tỷ lệ có cùng kg nhưng khác tập nghiệp vụ | Chốt cùng phạm vi, thời điểm và bằng chứng quyền |

## Bài thực hành

Các bài độc lập. Chỉ sử dụng dữ kiện trong từng bài, không cộng thêm thay đổi vào fixture S01 trừ khi đề yêu cầu rõ.

### Bài 1. Đổi đơn vị rồi tính tỷ lệ

Một dòng đơn có kế hoạch 0,8 t. Hai lần giao đã ghi sổ lần lượt 250000 g và 0,45 t. Cả ba lượng là khối lượng cùng sản phẩm, cùng kỳ và snapshot, không có hủy/trả lại.

1. Tính kế hoạch và thực giao theo kg.
2. Tính tỷ lệ đáp ứng theo khối lượng.
3. Giải thích vì sao phép cộng 250000 + 0,45 không dùng được làm tử số trực tiếp.

### Bài 2. Đơn vị thống nhất nhưng tổng hợp sai

Có hai dòng kế hoạch: B01 = 1000 kg, B02 = 100 kg. Giao hợp lệ: B01 có 400 kg và 500 kg; B02 có 50 kg. Toàn bộ dữ liệu đã về kg, tập chứng từ đầy đủ.

1. Tính tỷ lệ tổng đúng và trung bình hai tỷ lệ dòng.
2. Nếu join kế hoạch trực tiếp với ba dòng giao rồi SUM kế hoạch, mẫu số sai là bao nhiêu?
3. Đề xuất một cách mô hình hóa không nhân kế hoạch.

### Bài 3. Thùng và chiếc

Vật tư X có đơn vị cơ sở chiếc; quan hệ được duyệt là 1 thùng X = 12 chiếc X. Kế hoạch 10 thùng X, thực giao 100 chiếc X. Vật tư Y cũng dùng nhãn “thùng” nhưng chưa có quan hệ quy đổi được xác nhận. Đây là tình huống đơn vị phụ thuộc vật tư, không phải quy tắc chung của đơn vị đo khối lượng.

1. Tính tỷ lệ của X sau chuẩn hóa.
2. Có thể lấy hệ số của X để quy đổi 2 thùng Y không?
3. Có thể cộng số chiếc X vào 2450 kg của fixture S01 không? Cách hiển thị nào giữ đúng ý nghĩa?

### Bài 4. Bẫy null khi đổi đơn vị

Bắt đầu lại từ S01. D02 bị thiếu đơn vị nên `NormalizedQuantity` là null. Tất cả dòng khác giữ nguyên. Một báo cáo dùng SUM bỏ qua null và vẫn cho người dùng thấy tỷ lệ tính trên kế hoạch 3000 kg.

1. Tính con số thực giao và tỷ lệ mà báo cáo lỗi sẽ hiện.
2. Vì sao không được ký nghiệm thu dù phép chia của các số còn lại đúng?
3. Viết một tiêu chí Given–When–Then cho trường hợp này.

### Bài 5. Giá trị không đổi khi đổi cách biểu diễn nguồn

Bắt đầu lại từ S01. Nguồn sửa cách biểu diễn D01 từ 1,2 t sang 1200000 g; không có thay đổi nghiệp vụ, quyền, trạng thái hoặc snapshot.

1. Lượng chuẩn D01, tổng thực giao và tỷ lệ phải thay đổi thế nào?
2. Cần so bằng chứng gì ngoài grand total để phát hiện có dòng khác bị mất bù vào?

## Câu hỏi tự kiểm tra

1. Quantity có annotation tham chiếu unit có đồng nghĩa đã quy đổi sang unit đích không?
2. Khi nào 0 giao là giá trị hợp lệ, khi nào đó là trạng thái chưa biết?
3. Vì sao kilogram của nhiều vật tư có thể được cộng cho “khối lượng giao” nhưng chưa chắc dùng cho một KPI chất lượng hay sản lượng tương đương?
4. Vì sao conversion thành null cần cổng kiểm tra riêng trước SUM?
5. Muốn tính tỷ lệ chung sau khi lọc một vật tư, nên lấy trung bình tỷ lệ cũ hay tính lại từ hai lượng chuẩn?
6. Khi lookup hệ số có hai bản ghi khớp, chỉ nhìn tổng đúng đã đủ chấp nhận chưa?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Kế hoạch 800 kg; giao 250 + 450 = 700 kg; tỷ lệ 700/800 = 87,5%. Hai số nguồn đang ở g và t, nên cộng chữ số trực tiếp không tạo ra một lượng có đơn vị chung.

**Bài 2.** Kế hoạch tổng 1100 kg; giao tổng 950 kg; tỷ lệ 950/1100 × 100 ≈ 86,363636%. Tỷ lệ dòng là 90% và 50%, trung bình 70% không phải tỷ lệ khối lượng chung. Join thô làm kế hoạch thành 1000×2 + 100 = 2100 kg. Gom giao thành một dòng trên mỗi B01/B02 trước khi ghép kế hoạch; sau đó cộng mỗi kế hoạch đúng một lần.

**Bài 3.** X có kế hoạch 120 chiếc, giao 100 chiếc, tỷ lệ khoảng 83,333333%. Không dùng hệ số X cho Y nếu chưa xác nhận dữ liệu tương ứng; lượng chuẩn Y và tổng chịu ảnh hưởng phải bị chặn/đánh dấu chưa đủ cơ sở. Không cộng chiếc vào kg. Có thể hiển thị hai measure hoặc hai khối riêng: khối lượng S01 = 2450 kg; lượng X = 100 chiếc với kế hoạch 120 chiếc và tỷ lệ riêng.

**Bài 4.** Tổng thiếu D02 là 2450−600 = 1850 kg; tỷ lệ lỗi 1850/3000 × 100 ≈ 61,666667%. Không được ký vì tập lượng cần tính chưa quy đổi đầy đủ. Tiêu chí mẫu: **Given** D02 thuộc tập hợp lệ nhưng thiếu unit, **When** tính tổng S01, **Then** không công bố 1850 kg hay 61,67% như chỉ tiêu đầy đủ; phát trạng thái lỗi đơn vị và giữ khóa D02 cho vai trò xử lý được phép. Khi sửa đúng về g và nạp lại nhất quán, giá trị chuẩn trở lại 2450 kg và 81,67%.

**Bài 5.** D01 vẫn 1200 kg; tổng vẫn 2450 kg và tỷ lệ 81,666666…%. So số dòng, tập khóa D01–D07, tham chiếu dòng đơn, lượng chuẩn từng khóa, nguồn/quy tắc quy đổi và snapshot. Bằng nhau ở grand total không loại trừ hai lỗi bù trừ.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Annotation thể hiện liên kết ngữ nghĩa giữa giá trị và đơn vị, không tự chứng minh phép quy đổi đã diễn ra.
2. 0 hợp lệ khi có giá trị 0 đã xác nhận hoặc tập giao đầy đủ thật sự không có giao cho dòng kế hoạch. Lỗi tải, thiếu quyền, thiếu quantity/unit hay lỗi quy đổi không được tự đổi thành 0.
3. Tổng khối lượng là đại lượng có thể cộng trong phạm vi đã định. Chỉ tiêu chất lượng hay sản lượng tương đương có thể cần trọng số/quy tắc nghiệp vụ khác; đổi mọi thứ về kg chưa cung cấp các quy tắc đó.
4. Vì SUM có thể bỏ qua null và công bố một tổng thiếu dòng như thể đã đủ. Cần trạng thái chuyển đổi và kiểm tra độ đầy đủ/phạm vi trước công bố.
5. Tính lại từ SUM lượng tử số chuẩn và SUM lượng mẫu số chuẩn của đúng phạm vi sau lọc; không lấy trung bình không trọng số các tỷ lệ.
6. Chưa. Phải kiểm tra cardinality và khóa, chọn đúng một quy tắc. Các dòng nhân đôi hoặc sai hệ số có thể bù trừ tổng một cách tình cờ.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa rõ đại lượng và nghiệp vụ: đặt, giao, net/gross, tồn hay phát sinh.
- [ ] Quy định những vật tư/đại lượng nào được phép gộp và những nhóm phải tách.
- [ ] Giá trị nguồn luôn có unit nguồn; mapping mã đã được xác nhận, không suy từ nhãn mơ hồ.
- [ ] Chọn unit đích phù hợp cho cả tử số lẫn mẫu số.
- [ ] Phân biệt hệ số đo lường chung với hệ số phụ thuộc vật tư/ngữ cảnh.
- [ ] Quy đổi ở hạt còn đủ thông tin chọn quy tắc; giữ nguồn và bằng chứng quy đổi.
- [ ] Lookup không nhân dòng; khóa chứng từ và khóa tham chiếu được kiểm tra.
- [ ] Lỗi/null/không tương thích không bị gán hệ số 1 hoặc coalesce thành 0.
- [ ] Kế hoạch không bị nhân theo số lần giao; không chữa bằng SUM DISTINCT số đo.
- [ ] Tỷ lệ tổng được tính từ tổng lượng chuẩn, đúng thứ tự aggregation.
- [ ] Bộ lọc, quyền và snapshot giữa hai lượng nhất quán.
- [ ] Làm tròn/scale được phân biệt với đổi đơn vị; đối chiếu giá trị gốc trước dung sai.
- [ ] Có ca đổi cách biểu diễn nguồn nhưng không đổi lượng chuẩn, ca sai đơn vị, thiếu unit và lookup mâu thuẫn.
- [ ] Kết quả được kiểm tra theo khóa, vật tư và toàn phạm vi, không chỉ grand total.
- [ ] Bằng chứng ghi rõ đây là phép tính fixture hay quan sát runtime thực tế.

## Tài liệu tham khảo

Các tài liệu chính thức hỗ trợ khả năng sản phẩm và khái niệm tương ứng. Fixture, hợp đồng chỉ tiêu, mã giả, số liệu và tiêu chí nghiệm thu trong bài là thiết kế học tập riêng. Chọn đúng edition, release, mô hình và đường kết nối của môi trường triển khai; không suy các tính năng của một lớp SAP tự có trong mọi lớp khác.

1. [SAP Help — CDS View Entity: Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions): chữ ký `unit_conversion`, cơ sở quy tắc đơn vị và cơ chế xử lý lỗi; đối chiếu phiên bản đang sử dụng.
2. [SAP Help — Units of Measure, SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/a07cbd534f22b44ce10000000a174cb4.html): đơn vị cơ sở, đơn vị thay thế và hệ số tương ứng trong dữ liệu vật tư.
3. [SAP Help — Specify Semantic Types for Measures and Attributes, SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7272c0e8be34ce782d04304580c0243.html): ngữ nghĩa quantity/unit khi mô hình hóa.
4. [SAP Help — Create a Conversion Measure for Units, SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/965ce56c835b4e4aaf8712c106d91719.html): quy đổi measure về đơn vị thống nhất trong analytic model phù hợp.
5. [SAP Help — Calculated Measures, ABAP Analytics](https://help.sap.com/viewer/67127c83ae1a4917b6b65ec222416894/sap_cross_product_abap/en-US/57b9b2d9f8d249748460069fc2feff51.html): công thức từ toán hạng tổng hợp và khác biệt với tính biểu thức ở từng dòng SQL.
6. [SAP Help — Work with Unit Conversion, SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/49a277fa71dd4d42af8197228efe6e1b.html): unit conversion measure, unit group và giới hạn loại mô hình.
7. [SAP Help — Quantity Conversion Types, BI Platform](https://help.sap.com/saphelp_em700_ehp01/helpdata/en/1c/1b5d427609c153e10000000a1550b0/content.htm?no_cache=true): phân biệt quy tắc đơn vị dùng chung và quy đổi đặc thù theo đối tượng trong cơ chế được tài liệu này mô tả; tham chiếu khái niệm có phiên bản, không mặc định giao diện cũ áp dụng nguyên trạng cho BW/4HANA.
