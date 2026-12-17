# Kiểm tra lô nguyên liệu và lượng cấp khi nồng độ thực khác giá trị trong công thức

## 1. Mục tiêu của bài học

Trong **SAP PP-PI (Production Planning for Process Industries)**, công thức sản xuất thường dùng một **hàm lượng/độ tinh khiết chuẩn** của nguyên liệu. Trên thực tế, cùng một loại nguyên liệu có thể được nhập thành nhiều **batch/lô** với kết quả kiểm nghiệm khác nhau. Nếu đội sản xuất cứ cấp đúng khối lượng trong công thức chuẩn khi lô thực tế có nồng độ thấp hơn, mẻ có thể thiếu hoạt chất. Nếu chỉ tăng nguyên liệu mà không giảm phần dung môi, mẻ lại có thể vượt dung tích thiết bị. Nếu chọn lô đã hết hạn hoặc chưa qua kiểm nghiệm, dù phép tính đúng thì quy trình vẫn sai.

Bài thuộc chương **Sản xuất theo mẻ SAP PP-PI** của mô-đun **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để xác định sai lệch. Trọng tâm là kiểm **lô nguyên liệu, kết quả QM, hiệu lực công thức, khối lượng hoạt chất, lượng cấp thực và khả năng truy vết đến process order**.

Tình huống sử dụng **PRACTICE_CONTEXT_ID = nha-may**, nhánh **“Mẻ phối trộn ME-20”** của bộ dữ liệu giả lập nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam. Mỗi nhánh trong bộ tình huống là độc lập; **không lấy tồn và chi phí từ lệnh lắp ráp MO-06, đơn theo khách hàng, máy MX-01 hay bảo trì PM-22 để tính lượng nguyên liệu của ME-20**. Không cộng chi phí bảo trì vào mẻ. Dữ liệu bài tập bỏ qua thuế.

Sau khi học, người học có thể:

1. Đối chiếu **nồng độ chuẩn trong công thức** với **nồng độ kiểm nghiệm thực tế theo batch**.
2. Tính lượng nguyên liệu và lượng nước phải cấp để giữ **khối lượng hoạt chất mục tiêu** và **khối lượng mẻ 1.000 kg**.
3. Chọn đúng **NL-40**, loại **NL-39** đã quá hạn và **NL-41** chưa được duyệt; phân biệt tình trạng QM với khả dụng MM.
4. Xác minh **công thức CT-02 hiệu lực từ 18/06** và dữ liệu được lấy vào **process order liên quan đến mẻ ME-20** (số order SAP thực tế cần tra).
5. Đối chiếu **phiếu cân 250.000 g = 250 kg** với lượng dự kiến, lượng xuất kho thực tế và batch/material document.
6. Thiết kế ca chấp nhận, ca từ chối, kiểm soát sai đơn vị, sai lô, cấp dư và chứng từ gửi lặp.
7. Nêu được các giới hạn theo hệ thống SAP: **không phải mọi PP-PI đều tự tính bù hàm lượng theo batch**; cách cấu hình có thể khác.

> Tất cả mã ME-20, CT-02, NL-39/NL-40/NL-41 và số liệu bài học là dữ liệu giả lập. Công thức trong bài giả định nồng độ **% theo khối lượng (w/w)**, nước không đóng góp hoạt chất đang xét, không có hao hụt trước khi cấp vào bồn. Đây là giả định tính toán từ dữ kiện; trên nhà máy thật phải kiểm chứng đơn vị phân tích, phương pháp đo, dung sai và quy định chất lượng.

## 2. Khóa dữ kiện của mẻ ME-20 trước khi thao tác

### 2.1. Thông số đầu vào bắt buộc

| Trường nghiệp vụ | Giá trị từ tình huống | Cách dùng trong bài |
|---|---|---|
| Nhà máy / đối tượng sản xuất | **NM01**, mẻ **ME-20** (mã tình huống, chưa cho số process order SAP) | Phạm vi kiểm chứng độc lập |
| Ngày thực hiện | **20/06/2026** | So với hiệu lực công thức, hạn lô, kết quả QM |
| Công thức | **CT-02**, hiệu lực từ **18/06/2026** | Chọn công thức phù hợp tại ngày chạy |
| Quy mô mẻ | **1.000 kg** | Tổng nguyên liệu và nước đưa vào bồn theo giả định |
| Công suất bồn giới hạn | **1.000 kg** | Không được tạo tải liệu **1.050 kg** |
| Lượng nguyên liệu chuẩn | **200 kg** | Khối lượng tương ứng nồng độ chuẩn |
| Nồng độ chuẩn | **50%** | Cơ sở của mục tiêu hoạt chất |
| Lượng nước chuẩn | **800 kg** | Phần bù khối lượng ở công thức ban đầu |
| Lô thực tế có thể xem xét | **NL-40**, nồng độ thực **40%** | Cần tính lại lượng cấp |
| Trạng thái NL-40 | Đã đạt kiểm nghiệm vào ngày **20/06** | Chỉ tiêu QM đạt, cần kiểm thêm khả dụng MM và thời hạn |
| Hạn của NL-40 | **30/06/2026** | Chưa hết hạn tại mốc 20/06 |
| Lô không được dùng NL-39 | Hết hạn **19/06/2026** | Quá hạn ở ngày cấp 20/06 |
| Lô không được dùng NL-41 | **Chưa được duyệt** | Không cấp khi chưa có quyết định chất lượng phù hợp |
| Phiếu cân nguyên liệu | **250.000 g** | Đổi ra **250 kg**, chưa đồng nghĩa MM đã post |

**Không có trong dữ kiện:** số tồn khả dụng của NL-40 tại storage location, mã vật tư nguyên liệu trong SAP, plant/SLoc chi tiết, số phiếu xuất, giá mua từng batch, nồng độ nước hay ngưỡng minimum remaining shelf life do doanh nghiệp thiết lập. Những thông tin này **không được tự bịa** khi kiểm chứng trên hệ thống thật; phải để *chưa xác minh* và yêu cầu dữ liệu khi cần.

### 2.2. Lưu ý về mối quan hệ giữa recipe và lệnh

**CT-02 hiệu lực từ 18/06** và ME-20 thực hiện ngày **20/06**. Điều đó cho biết **công thức được chỉ định** trong tình huống; trong SAP thực tế còn phải kiểm **plant, validity range, trạng thái phát hành, production version, master recipe/BOM và việc sao chép dữ liệu vào process order**. Không suy ra tự động rằng một công thức mới có hiệu lực sẽ ghi đè toàn bộ thành phần của lệnh đã phát hành trước đó.

**Mục tiêu hoạt chất** là dữ liệu phải giữ ổn định. **Khối lượng nguyên liệu và nước** là hai lượng cần thay đổi để phản ánh độ tinh khiết thực, chứ không phải tự sửa target yield hoặc capacity bồn.

## 3. Ba phép kiểm khác nhau: công thức, hàm lượng và bồn

### 3.1. Kiểm theo công thức chuẩn

Công thức gốc cho mẻ 1.000 kg:

\[
\begin{aligned}
Q_{\text{nguyên liệu chuẩn}} &= 200\ \mathrm{kg},\\
C_{\text{chuẩn}} &= 50\% = 0{,}50,\\
Q_{\text{nước chuẩn}} &= 800\ \mathrm{kg},\\
Q_{\text{hoạt chất yêu cầu}} &= 200\times0{,}50 = \mathbf{100\ kg},\\
Q_{\text{tổng chuẩn}} &= 200+800=\mathbf{1.000\ kg}.
\end{aligned}
\]

**100 kg** là khối lượng **hoạt chất**, không phải khối lượng nguyên liệu cần cấp. Nguyên liệu 200 kg ở 50% gồm 100 kg hoạt chất và 100 kg các thành phần không thuộc hoạt chất đang xét. Trộn với 800 kg nước tạo mẻ 1.000 kg với hàm lượng hoạt chất lý thuyết **10%**.

### 3.2. Kiểm theo nồng độ thực của NL-40

Lô **NL-40** chỉ có **40%** hoạt chất. Nếu muốn giữ đúng **100 kg hoạt chất**, lượng nguyên liệu cần cấp:

\[
Q_{\mathrm{NL40}}
=\frac{100\ \mathrm{kg\ hoạt\ chất}}{0{,}40}
=\mathbf{250\ kg}.
\]

Kiểm tra ngược:

\[
250\times0{,}40=\mathbf{100\ kg\ hoạt\ chất}.
\]

Phần **không phải hoạt chất** đi theo 250 kg nguyên liệu là \(250-100=150\) kg. Không nên “cộng thêm 100 kg hoạt chất” vào 250 kg nguyên liệu: hoạt chất **đã nằm trong** khối lượng nguyên liệu.

### 3.3. Kiểm giới hạn bồn và lượng nước

Vì bồn chỉ cho **1.000 kg**, lượng nước phải giảm tương ứng:

\[
Q_{\mathrm{nước}}
=1.000-250
=\mathbf{750\ kg}.
\]

Kiểm tổng:

\[
250+750=\mathbf{1.000\ kg}.
\]

Kiểm hàm lượng thành phẩm lý thuyết của mẻ đầu vào, trước các bước tách/hao hụt:

\[
\frac{250\times40\%}{250+750}
=\frac{100}{1.000}
=\mathbf{10\%}.
\]

Đây là phép tính khối lượng lý thuyết theo **dữ liệu bài học**, không thay thế QC kết quả sau pha chế. Nếu quy trình có phản ứng, hao hụt hoạt chất, thay đổi tỷ trọng hoặc hiệu chỉnh nồng độ theo thể tích, cần công thức và thông số riêng; đề bài không cung cấp những yếu tố đó.

### 3.4. Bảng đối chiếu trước và sau hiệu chỉnh

| Chỉ tiêu | CT-02 theo nồng độ chuẩn 50% | Đề xuất dùng NL-40 nồng độ thực 40% | Chênh lệch |
|---|---:|---:|---:|
| Nguyên liệu thô | **200 kg** | **250 kg** | **+50 kg** |
| Nước | **800 kg** | **750 kg** | **−50 kg** |
| Tổng vào bồn | **1.000 kg** | **1.000 kg** | **0 kg** |
| Hoạt chất | **100 kg** | **100 kg** | **0 kg** |
| Nồng độ hoạt chất lý thuyết của mẻ | **10%** | **10%** | **0 điểm %** |
| Giới hạn bồn | 1.000 kg | 1.000 kg | **Không vượt** |

**Tăng nguyên liệu 50 kg** tương đương tăng **25% so với 200 kg chuẩn**. Nồng độ nguyên liệu giảm **10 điểm phần trăm** từ 50% xuống 40%, tức giảm **20% theo tỷ lệ tương đối** so với 50%; đó không phải lý do tăng nguyên liệu đúng 20%. Phép chia \(100/0{,}40\) mới là cơ sở đúng.

## 4. Hai cách làm sai phải được phát hiện ngay

### 4.1. Giữ nguyên 200 kg NL-40 và 800 kg nước

~~~text
Raw actual batch: NL-40, 40% active
Issued raw planned incorrectly: 200 kg
Water: 800 kg
Total mass: 1,000 kg
Active: 200 * 40% = 80 kg
Active deficit: 100 - 80 = 20 kg
Final theoretical active concentration: 8%
~~~

Bồn không vượt mức nhưng **thiếu 20 kg hoạt chất**; nồng độ lý thuyết giảm từ **10% xuống 8%**. Nhìn tổng khối lượng 1.000 kg mà đánh dấu PASS là sai vì tiêu chí hoạt chất chưa đạt.

### 4.2. Tăng NL-40 lên 250 kg nhưng giữ nước 800 kg

~~~text
Raw: NL-40 250 kg * 40% = 100 kg active
Water: 800 kg
Total: 250 + 800 = 1,050 kg
Tank limit: 1,000 kg
Overload: 50 kg
Theoretical active concentration: 100 / 1,050 ≈ 9.5238%
~~~

Kịch bản này đủ **100 kg hoạt chất** nhưng **vượt giới hạn bồn 50 kg**. Hơn nữa, nếu coi toàn bộ 1.050 kg là mẻ và giữ nguyên giả định khối lượng, nồng độ chỉ khoảng **9,5238%**, không còn mục tiêu **10%** của mẻ 1.000 kg. Không được hợp thức hóa bằng cách thay trường capacity bồn mà thiếu chứng cứ thiết bị và phê duyệt.

### 4.3. Ma trận phát hiện lỗi nhanh

| Khối lượng NL-40 | Nước | Tổng mẻ | Hoạt chất | Đạt cả hai mục tiêu? |
|---:|---:|---:|---:|---|
| 200 kg | 800 kg | 1.000 kg | 80 kg | **Không** – thiếu hoạt chất |
| 250 kg | 800 kg | 1.050 kg | 100 kg | **Không** – vượt bồn |
| **250 kg** | **750 kg** | **1.000 kg** | **100 kg** | **Có**, nếu batch, QM và chứng từ hợp lệ |
| 200 kg | 750 kg | 950 kg | 80 kg | **Không** – thiếu khối lượng và hoạt chất |

**Không gọi một dòng là PASS chỉ dựa trên hai phép cộng**: vẫn cần xem lô, hiệu lực recipe, tồn MM, cân thực tế, thời điểm post và ràng buộc thiết bị.

## 5. Chọn batch theo chất lượng và hạn sử dụng

### 5.1. Bảng quyết định ba lô

| Batch | Thông tin được cung cấp | Đánh giá tại **20/06/2026** | Hành động |
|---|---|---|---|
| **NL-39** | Hết hạn **19/06/2026** | **Đã quá hạn** tại ngày thực hiện | **Loại** khỏi danh sách cấp phát; không tự sửa ngày hết hạn |
| **NL-40** | Nồng độ thực **40%**, đã đạt kiểm nghiệm, hết hạn **30/06/2026** | **Phù hợp theo dữ kiện chất lượng và hạn**, cần kiểm khả dụng kho và yêu cầu hạn còn lại nếu có | **Chọn có điều kiện**, tính lượng cấp **250 kg** |
| **NL-41** | **Chưa được duyệt** | Chưa có trạng thái chấp thuận chất lượng | **Không được cấp** cho mẻ đang xét |

**Còn hạn** khác **đủ số ngày hạn tối thiểu còn lại**. Từ 20/06 đến 30/06 chênh **10 ngày theo phép trừ ngày lịch**; nếu doanh nghiệp có ngưỡng minimum remaining shelf life cần lớn hơn mức này, phải xem rule thực tế trước khi dùng. Bài không cung cấp ngưỡng nên **không tự đặt ra** và cũng không suy NL-40 có tồn kho đủ 250 kg.

**Đã đạt kiểm nghiệm** khác **stock có thể xuất**. Cần xác minh **usage decision, batch status, stock type, unrestricted-use quantity, storage location, reservation/stock assignment** và các block khác. Tùy cấu hình QM–MM, một batch được chấp nhận về chất lượng nhưng số lượng chưa chuyển khỏi quality inspection stock vẫn có thể không xuất theo quy trình thông thường.

### 5.2. Các chiều batch không nên bỏ qua

| Nhóm kiểm | Trường/tình trạng | Vì sao cần? |
|---|---|---|
| Danh tính | Material ID, batch **NL-40**, plant/batch level, SLoc | Không dùng sai lô trùng mã trong tổ chức khác |
| Chất lượng | Inspection lot, characteristic **potency/assay**, kết quả **40%**, usage decision | Nồng độ thực phải có nguồn được duyệt |
| Hạn dùng | SLED/expiration **30/06**, ngày sản xuất/nhận nếu áp dụng | Ngăn dùng batch hết hạn |
| Trạng thái batch | Released/restricted/blocked theo thiết kế | Không tự dựa vào việc có batch master |
| Stock | Stock category và **available quantity ≥ 250 kg** tại nguồn phù hợp | Tính đúng không có nghĩa kho đủ hàng |
| Đơn vị | kg/g, batch-specific unit khi có, base unit | Tránh cấp sai **250.000 g** thành 250.000 kg |
| Tài liệu nguồn | COA/lab result, inspection record, batch classification | Có thể audit số **40%** |
| Quản trị | Người duyệt thay lô/hiệu chỉnh, ngày hiệu lực, change reason | Tránh thay công thức hoặc quyết định QC không phê duyệt |

Trong một số giải pháp SAP, nồng độ có thể được lưu dưới dạng **batch characteristic** và dùng trong **batch determination**, **active ingredient management**, **batch-specific units of measure** hoặc logic tùy chỉnh. **Không mặc định PP-PI tự điều chỉnh lượng reservation 200 → 250 kg chỉ vì đã chọn batch 40%**. Cần kiểm giải pháp đang triển khai có thực sự hỗ trợ và đã được cấu hình như vậy không.

### 5.3. Kiểm lô qua SAP: điểm xem tham khảo

| Nhu cầu | Điểm tra cứu điển hình nếu có trong hệ thống | Điều phải đối chiếu |
|---|---|---|
| Xem batch master | **MSC3N** hoặc ứng dụng batch tương ứng | Material, batch, plant, SLED, status, đặc tính |
| Xem số tồn | **MMBE**, stock overview/batch stock app | Kho, stock type, unrestricted/quality/blocked, lượng khả dụng |
| Xem chất lượng | **QA32/QA33**, inspection lot/usage decision apps | Inspection lot, kết quả assay 40%, quyết định sử dụng |
| Xem công thức / order | **C203** (master recipe display) và **COR3** (process order display) khi phù hợp | CT-02, production version, BOM/recipe, component list |
| Xem vật tư đã cấp | **MIGO** display, **MB51** hoặc Material Documents app | Movement, batch NL-40, 250 kg, order reference |
| Xem xác nhận/PI | Process order confirmation, PI sheet/XSteps/MES integration theo triển khai | Lượng thực cân, thời điểm, người xác nhận |

Tên ứng dụng và transaction thay đổi theo **SAP S/4HANA On-Premise/Cloud hoặc ECC**, phân quyền và triển khai PP-PI/QM. Dùng điểm xem **read-only** khi phân tích, không tự thay inspection result hay SLED để qua kiểm tra.

## 6. Công thức CT-02, production version và dữ liệu đã sao chép vào ME-20

### 6.1. Vì sao phải kiểm hiệu lực trước khi đổi lượng

Trong nhánh ME-20, **CT-02 có hiệu lực từ 18/06**, mẻ thực hiện **20/06/2026**. Nếu nhìn mỗi số **200 kg / 50%** mà không biết phiên bản công thức, có thể lập kế hoạch dựa trên một BOM/recipe không còn phù hợp với ngày sản xuất.

Trên SAP thực tế, hồ sơ cần:

1. **Master recipe / production version / BOM** đúng sản phẩm, plant và ngày hiệu lực.
2. Thông số chuẩn **200 kg nguyên liệu 50%, 800 kg nước, target 1.000 kg**, đơn vị và operation/phase.
3. Process order **gắn với mẻ ME-20** đã sử dụng phiên bản nào khi tạo/phát hành; có **snapshot component quantities** không? Số chứng từ SAP phải được tra trong hệ thống, không suy từ mã mẻ.
4. Nếu muốn dùng **NL-40 40%**, cơ chế hiệu chỉnh do **formula calculation, batch-specific conversion hay thao tác được phê duyệt**?
5. Nếu lệnh đã released, có cần **change control/re-release** và xác nhận người chịu trách nhiệm chất lượng/quy trình không?
6. Có **process instruction/PI sheet/MES weight ticket** ghi lượng mục tiêu mới không?

**Không sửa recipe chuẩn 50% thành 40% cho mọi công ty/mọi batch** chỉ vì mẻ này chọn NL-40. Nếu có nhiều batch với độ tinh khiết khác nhau, thay đổi toàn cục dễ khiến những mẻ dùng 50% bị sai. Quy tắc thiết kế nên giữ **active target cố định** và tính lượng theo **batch assay thực tế**, kèm phiên bản và phê duyệt phù hợp.

### 6.2. Bảng “trước – điều chỉnh theo batch” của ME-20

| Thuộc tính | Master recipe CT-02 (chuẩn) | Kế hoạch cấp cho mẻ ME-20 (đề xuất) | Điều phải lưu |
|---|---|---|---|
| Recipe ID | CT-02 | **CT-02**, không tự đổi phiên bản | Ngày hiệu lực từ 18/06 |
| Mẻ / liên kết order | Dữ liệu mẫu 1.000 kg | **ME-20**, ngày 20/06 | Tra số process order thực tế và phase |
| Raw concentration | **50%** | **40% của NL-40** | QM result + batch characteristic |
| Active mass required | **100 kg** | **100 kg** | Rule calculation |
| Raw input | **200 kg** | **250 kg** | Component adjustment/approved instruction |
| Water input | **800 kg** | **750 kg** | Process ingredient/utility instruction |
| Total input | **1.000 kg** | **1.000 kg** | Tank capacity and mass check |
| Lot eligibility | Chưa ràng NL-40 | **NL-40** đã nghiệm thu, hạn 30/06 | QM/SLED/stock |
| Scale ticket | Không nêu | **250.000 g** | Conversion **250 kg**, trace weigh slip |

Tại cột “ME-20 đề xuất”, **250 kg/750 kg là lượng mục tiêu được tính**, không phải xác nhận cả hai thành phần đã thực sự được xuất kho/cân. Dữ kiện chỉ đưa ra phiếu cân **250.000 g cho nguyên liệu**; **không có phiếu cân nước hoặc material document xác nhận nước đã cấp**. Chỉ sau khi có bằng chứng thực hiện mới được điền cột *Actual* trong hồ sơ.

### 6.3. Khi không có tính năng tự động theo nồng độ

Nếu hệ thống chỉ quản lý công thức chuẩn, việc thay batch có thể **không tự thay reservation**. Phương án phải được duyệt có thể là:

- Dẫn xuất lượng theo **batch-specific active-content formula** nếu mô hình hỗ trợ và master data đủ.
- Hiệu chỉnh **component required quantity/PI instruction của chính ME-20** theo tính toán đã được duyệt, giữ recipe master chuẩn.
- Tạo **recipe alternative/production version** thích hợp nếu cần cho nhiều mẻ, có change control và hiệu lực rõ ràng.
- Tính ngoài hệ thống dưới kiểm soát và nhập lại chỉ qua **quy trình được phê duyệt**, lưu người tính/người duyệt.

Không tự sửa trực tiếp bảng dữ liệu SAP, tạo material document thủ công không có process order reference, hoặc thay batch sau khi đã xuất kho mà không theo quy trình reversal/correction.

## 7. Đổi đơn vị trên phiếu cân: 250.000 g không phải 250.000 kg

### 7.1. Phép đổi phải có trên workpaper

Theo hệ mét:

\[
1\ \mathrm{kg}=1.000\ \mathrm{g}.
\]

Vì vậy:

\[
Q_{\mathrm{phiếu\ cân}}
=\frac{250.000\ \mathrm{g}}{1.000\ \mathrm{g/kg}}
=\mathbf{250\ kg}.
\]

Đối chiếu theo nguyên liệu NL-40:

~~~text
Batch actual concentration             = 40%
Approved raw quantity target           = 250 kg
Weigh slip                             = 250,000 g
Weigh slip converted                   = 250 kg
Raw weight variance vs approved target = 0 kg
Active ingredient represented          = 250 * 0.40 = 100 kg
~~~

**Phiếu cân khớp lượng mục tiêu** chỉ chứng minh tại thời điểm cân ghi nhận đúng số trong tình huống. Nó **không chứng minh** material document xuất kho đã post, lô NL-40 đang ở stock type hợp lệ hay lượng thực sự vào bồn bằng lượng đã cân. Cần truy từ ticket cân đến batch, process order, thời điểm, UoM, confirmation và MM goods issue.

### 7.2. Các lỗi đơn vị cần thử từ chối

| Tình huống | Nhận định | Tiêu chí xử lý |
|---|---|---|
| Phiếu cân **250.000 g**, hệ thống cơ sở **kg** | Chuyển đổi đúng ra **250 kg** | PASS nếu reference, batch và kho đúng |
| Người nhập **250.000 kg** vì không đổi đơn vị | Lớn gấp **1.000 lần** lượng mục tiêu | REJECT trước khi post |
| Người nhập **250 g** thay vì 250 kg | Chỉ **0,25 kg**, thiếu nghiêm trọng | REJECT |
| Phiếu cân 250 kg nhưng batch trên ticket là NL-39 | Khối lượng đúng, lô quá hạn | REJECT |
| Phiếu cân 250 kg nhưng batch trên MM document là NL-41 | Lô chưa được duyệt | REJECT |
| Ticket 250 kg nhưng đã GI 250 kg rồi MES gửi lại | Nguy cơ xuất trùng thành 500 kg | Đối chiếu reference/idempotency trước khi reprocess |

Các điều kiện **REJECT** ở đây là **kỳ vọng kiểm soát nghiệp vụ**. SAP có thể báo lỗi, warning, block chứng từ hoặc cần cấu hình validation để ngăn; không khẳng định tất cả hệ thống có sẵn rule chặn tương ứng.

### 7.3. Cân thực tế và lượng phát hành

Trong PP-PI có thể xuất hiện ba con số độc lập:

| Lớp dữ liệu | Ví dụ với NL-40 | Ý nghĩa |
|---|---:|---|
| **Master recipe standard** | **200 kg** | Giá trị chuẩn theo 50% |
| **Approved order/PI target** | **250 kg** | Lượng phải cấp theo assay 40% |
| **Scale actual** | **250.000 g = 250 kg** | Lượng ghi trên phiếu cân |
| **MM actual goods issue** | **Chưa được tình huống cung cấp** | Chỉ lấy từ material document, không tự gán 250 kg |
| **Water actual charge** | **Chưa được tình huống cung cấp** | Cần cân/flowmeter/confirmation tương ứng |

Kết luận có căn cứ: **tính toán và phiếu cân nguyên liệu khớp 250 kg**. Kết luận chưa đủ căn cứ: **“cả mẻ đã thực cấp 1.000 kg và GI đã hoàn tất”**. Người kiểm thử phải ghi rõ khoảng thiếu bằng chứng thay vì điền số mong đợi vào *actual*.

## 8. Quy trình thực hành trên SAP PP-PI và liên kết QM/MM

### Bước 1 — Khóa phạm vi mẻ

Ghi **NM01, ME-20, ngày 20/06/2026, CT-02**, target **1.000 kg**, bồn giới hạn **1.000 kg**. Với hệ thống thật, bổ sung plant, material, process order number, phase, resource và batch-managed component IDs. Kiểm số liệu đang ở **QAS/bản sao đào tạo** trước khi sửa hoặc post chứng từ.

### Bước 2 — Đọc master recipe và process order

Tra recipe **CT-02**, ngày hiệu lực **18/06**, component raw **200 kg ở 50%** và nước **800 kg**. Đọc lệnh **ME-20** để xem có đúng recipe/production version, component/phase quantities và status; không dùng recipe master hiện tại để khẳng định lệnh đã sao chép cùng số nếu chưa mở order.

### Bước 3 — Thu kết quả lab và kiểm chứng nồng độ

Xem inspection lot, characteristic assay và **approved result 40% cho batch NL-40**. Kiểm ngày kết quả, đơn vị đo, material/batch/plant và người/nguồn phê duyệt. Nồng độ 40% phải gắn với **lô thực tế**; không dùng 50% danh nghĩa của material master thay cho kết quả đã duyệt.

### Bước 4 — Loại những lô không hợp lệ

- **NL-39:** hết hạn **19/06**, không dùng ngày 20/06.
- **NL-41:** chưa được duyệt, không dùng cho mẻ đang xét.
- **NL-40:** đã đạt QM, hạn **30/06**; kiểm thêm batch stock unrestricted, blocked indicator, lượng khả dụng và quy định hạn tối thiểu nếu có.

Không chọn NL-39 rồi thay SLED lên 30/06 để “hợp thức”, cũng không chuyển NL-41 sang unrestricted bằng thao tác vượt quy trình QM.

### Bước 5 — Tính công thức bù nồng độ

~~~text
Target active mass = 200 kg * 50% = 100 kg
Actual batch assay = 40%
Corrected NL-40 = 100 kg / 0.40 = 250 kg
Corrected water = 1,000 - 250 = 750 kg
Total target input = 1,000 kg
~~~

Chụp bản tính, mã công thức, nguồn assay, người tính và người phê duyệt. Nếu hệ thống có **active ingredient calculation** đã được cấu hình, so công thức tính thủ công với quantity được hệ thống đề xuất.

### Bước 6 — Phê duyệt thay đổi lượng của riêng mẻ

Trong quy trình được doanh nghiệp cho phép, cập nhật **ME-20/PI instruction hoặc component quantity** thành raw **250 kg**, water **750 kg**, giữ target **1.000 kg**. Không tự sửa **CT-02 chuẩn 50%** cho toàn nhà máy. Nếu status lệnh không cho thay, theo change process hoặc re-release/replanning phù hợp; không thực hiện thay đổi lén bằng quyền cao hơn.

### Bước 7 — Đối chiếu reservation và kiểm stock

Trước khi cấp, xem reservation/component requirement (nếu được tạo) đã phản ánh **250 kg NL-40** chưa. Kiểm stock thực tế tại SLoc:

- Có đủ **ít nhất 250 kg** NL-40 thuộc stock type được phép?
- Batch classification/assay 40% và SLED có đúng?
- Có reservation khác đã giữ lượng không; ATP/batch availability có phù hợp?
- Có alternate batch hoặc stock transfer phải thực hiện trước không?

Nếu không đủ 250 kg **không được báo “PASS vì công thức đã đúng”**. Đây là **shortage blocker** cần bổ sung vật tư hoặc quyết định đổi kế hoạch đã phê duyệt.

### Bước 8 — Cân NL-40 và xác minh phiếu cân

Phiếu cân nêu **250.000 g**, quy về **250 kg**. Kiểm batch trên cân có phải **NL-40**, thiết bị cân/phiếu có nhận dạng, ngày giờ, người thực hiện, trạng thái hợp lệ và reference về ME-20/phase hay không. Các ngưỡng dung sai cân và yêu cầu hiệu chuẩn **không được cung cấp trong tình huống**; nếu quy trình thực có, phải kiểm riêng.

### Bước 9 — Cấp nguyên liệu và nước qua quy trình được duyệt

Tùy triển khai, consumption của raw material có thể được ghi bằng **goods issue cho process order** (thường movement type 261 trong các luồng phù hợp), backflush/confirmation hoặc interface PI/MES được kiểm soát. Nước có thể là **vật tư quản lý tồn** hoặc **process utility** theo thiết kế. Chỉ xác nhận actual khi có chứng cứ tương ứng:

- **Raw NL-40 250 kg:** material document, order reference, batch và UoM nếu GI được post.
- **Water 750 kg:** phiếu cân/flowmeter/phase record hoặc material document theo mô hình quản lý nước.
- **Total charged ≤ 1.000 kg:** tổng actual raw+water tại thời điểm hoàn tất cấp, không chỉ plan.
- **Không cấp trùng:** GI/PI message gửi lại phải có business key/reference để kiểm.

Chưa có số chứng từ thực trong tình huống nên không tự tạo material document number hoặc tuyên bố đã post.

### Bước 10 — Kiểm lệnh, chất lượng sau pha và đối chiếu hậu kiểm

Đối chiếu **process order thực tế liên kết với mẻ ME-20**, input theo batch, phiếu cân và confirmation. Nếu quy trình cần **QM kiểm kết quả thành phẩm**, dùng kết quả thực trước khi release lô thành phẩm; không chỉ dựa vào phép tính lý thuyết 10%. Đối chiếu các lượng đầu ra của cùng nhánh khi có chứng từ thực (mục 10), không cộng giá trị của các nhánh lắp ráp/bảo trì.

## 9. Truy vết từ nồng độ lab đến phiếu xuất kho

### 9.1. Sơ đồ kiểm chứng

~~~mermaid
flowchart TD
    A["CT-02 hiệu lực 18/06: 200 kg × 50% + 800 kg nước"] --> B["Mục tiêu: 100 kg hoạt chất trong 1.000 kg"]
    C["QM: batch NL-40 assay 40%, đã đạt, SLED 30/06"] --> D["Batch eligibility & MM stock availability"]
    B --> E["Tính 100 / 0,40 = 250 kg NL-40"]
    D --> E
    E --> F["Điều chỉnh mục tiêu ME-20: raw 250 + nước 750"]
    F --> G["Duyệt công thức/cấp theo mẻ"]
    G --> H["Phiếu cân NL-40 250.000 g = 250 kg"]
    H --> I["Đối chiếu actual GI/PI message theo order + batch"]
    I --> J["Kiểm actual nước 750 kg và tổng nạp 1.000 kg"]
    J --> K["Mass balance và QM kiểm đầu ra theo quy trình"]
~~~

**Không có mũi tên nào tự đồng nghĩa một chứng từ đã post.** Sơ đồ thể hiện những chứng cứ **cần có**. Nếu một bước thiếu dữ liệu, đánh dấu *pending/blocked* tại bước đó và không tự điền actual bằng expected.

### 9.2. Khóa đối chiếu tối thiểu

~~~text
Batch/case ID             : ME-20
SAP process order         : [actual order ID, not supplied in case]
Plant                     : NM01 (mã trong bộ tình huống)
Manufacturing date        : 20/06/2026
Recipe                    : CT-02 (valid from 18/06/2026)
Raw material and batch    : [material master ID] / NL-40
Assay/result               : 40% (QM-approved source)
Required active mass      : 100 kg
Corrected raw target      : 250 kg
Weigh slip                 : 250,000 g = 250 kg
Water target               : 750 kg
Tank maximum               : 1,000 kg
Actual material document  : [only after posting]
Actual water record       : [only after actual measurement]
Approval/change reference : [only after approval]
~~~

Không giả định chỉ **batch number NL-40** là khóa duy nhất trên mọi hệ thống. Batch level có thể theo plant/material/client tùy kiến trúc; khi điều tra cần dùng **material + batch + plant hoặc scope thực tế** để tránh đối chiếu nhầm.

### 9.3. Phân biệt các phép chênh lệch

| Phép so | Công thức | Kết quả/tình trạng từ dữ kiện |
|---|---|---|
| Assay chênh chuẩn | 40% − 50% | **−10 điểm %** |
| Raw plan tăng | 250 − 200 | **+50 kg** |
| Water plan giảm | 750 − 800 | **−50 kg** |
| Active target chênh | 250×40% − 200×50% | **0 kg** |
| Tank mass target chênh | (250+750) − (200+800) | **0 kg** |
| Weigh slip so raw target | 250.000 g / 1.000 − 250 kg | **0 kg** |
| Raw MM actual so approved target | Actual GI − 250 kg | **Chưa tính được**: chưa có material document |
| Water actual so target | Actual water − 750 kg | **Chưa tính được**: chưa có dữ liệu thực |

Không chuyển các dòng **“chưa tính được” thành 0** trong bảng nghiệm thu. Zero variance là một kết luận có thể kiểm toán, chỉ ghi khi có giá trị thực.

## 10. Liên hệ đầu ra cùng nhánh ME-20 để kiểm khối lượng

Mục đích chính của bài là **lượng cấp và lựa chọn batch**, nhưng phép đóng cân bằng vật chất có thể dùng để phát hiện lỗi cấp không rõ nguyên nhân. Trong đúng nhánh **ME-20**, tình huống còn cung cấp:

| Đầu ra ME-20 | Khối lượng | Ghi chú tình huống |
|---|---:|---|
| Đồng sản phẩm **SP-A** | **600 kg** | Batch **A1: 400 kg đạt**, **A2: 200 kg đang chờ kiểm** |
| Đồng sản phẩm **SP-B** | **300 kg** | Batch **B1: 300 kg đạt** |
| Phụ phẩm **PP-20** | **60 kg** | Đầu ra phụ phẩm riêng |
| Hao hụt | **40 kg** | Ghi nhận riêng, **không nhập kho** |
| **Tổng vật chất** | **1.000 kg** | 600 + 300 + 60 + 40 |

**Mass balance theo số giả định của bài:**

\[
\text{Input } 250+750=1.000\ \mathrm{kg}
=\text{Output } 600+300+60+40=1.000\ \mathrm{kg}.
\]

Điều này kiểm **bảo toàn khối lượng**, không tự khẳng định tất cả sản phẩm đã đạt chất lượng hoặc đã được nhập kho thành phẩm. **A2 200 kg còn chờ QM**, không được coi là unrestricted stock. Trước khi A2 được giải phóng, tổng đồng sản phẩm khả dụng chỉ **400 + 300 = 700 kg** theo dữ liệu; sau khi A2 đạt là **900 kg**. Phụ phẩm và hao hụt không cộng vào số đồng sản phẩm khả dụng.

**Giới hạn của mass balance:** nếu bỏ phiếu nhập phụ phẩm **PP-20 60 kg**, chỉ có thể giải thích **600+300+40=940 kg**, thiếu **60 kg vật chất**; đây là lỗi ghi nhận đầu ra, **không phải lý do để cấp thêm 60 kg nguyên liệu**. Tình huống cũng quy định một khoản giảm chi phí phụ phẩm **600.000 đồng**, nhưng khoản này thuộc **kiểm soát phân bổ giá thành** và không làm đổi phép tính lượng cấp **NL-40 250 kg / nước 750 kg**. Không sử dụng số chi phí này để quy đổi thành kg nguyên liệu.

## 11. Các ca từ chối bắt buộc

### 11.1. Từ chối lô nguyên liệu sai

| Test | Dữ kiện thử | Expected business result | Chứng cứ |
|---|---|---|---|
| **BAT-NEG-01** | Chọn **NL-39** ngày 20/06 | **Không được sử dụng** vì đã hết hạn 19/06 | Batch master/SLED, ngày cấp, message hoặc phê duyệt từ chối |
| **BAT-NEG-02** | Chọn **NL-41** chưa được duyệt | **Không được cấp** cho ME-20 | QM usage decision/stock status |
| **BAT-POS-01** | Chọn **NL-40** 40%, QM đã đạt, còn hạn | Có thể chọn **nếu** stock/other controls hợp lệ | Batch master, assay record, SLED, stock |
| **BAT-NEG-03** | NL-40 không có đủ unrestricted quantity 250 kg | **Không post cấp vượt khả dụng** theo policy | Stock report, reservation, error/warning details |

Tùy cấu hình, hệ thống có thể thực thi bằng **batch determination rule, shelf-life check, QM stock control, validation, approval hoặc thao tác thủ công có giám sát**. Nếu hệ thống đang cho NL-39/41 đi qua, đó là **control gap cần ghi nhận**, không hợp thức hóa bằng cách nói “SAP đã cho phép”.

### 11.2. Từ chối sai số học và thiết bị

| Test | Lượng thử | Kết quả tính | Kỳ vọng |
|---|---|---|---|
| **CAL-NEG-01** | NL-40 **200 kg**, nước **800 kg** | Hoạt chất **80 kg**, thiếu 20 kg | Reject plan/hold release |
| **CAL-NEG-02** | NL-40 **250 kg**, nước **800 kg** | Tổng **1.050 kg**, vượt 50 kg | Reject over-capacity |
| **CAL-POS-01** | NL-40 **250 kg**, nước **750 kg** | Hoạt chất 100 kg, tổng 1.000 kg | Accept calculation, còn kiểm batch và actual |
| **UOM-NEG-01** | Nhập phiếu cân **250.000** nhưng chọn đơn vị **kg** | Sai 1.000 lần | Reject |
| **UOM-POS-01** | Phiếu cân 250.000 g → 250 kg | Chênh lệch target 0 kg | Accept weight reconciliation |

**Không tự sửa tỷ lệ 40% thành 50%** để câu phép tính chuẩn giữ nguyên. Nồng độ 40% là kết quả kiểm nghiệm của NL-40; nếu kết quả sai cần quy trình retest và quyết định QM, không phải thay số trong order để né lỗi.

### 11.3. Từ chối chứng từ trùng hoặc thiếu nguồn

| Test | Tình huống | Điều cần chứng minh |
|---|---|---|
| **DOC-NEG-01** | Phiếu cân NL-40 đã được ghi nhận, interface gửi lại | Không tạo hai lần GI/consumption cho cùng reference |
| **DOC-NEG-02** | Material document ghi batch **NL-39**, phiếu cân ghi NL-40 | Phát hiện mismatch và xử lý correction theo chứng từ |
| **DOC-NEG-03** | Có target raw 250 kg nhưng actual GI chưa có | Không đánh dấu đã cấp hoàn tất |
| **DOC-NEG-04** | Chỉ chứng minh raw 250 kg, thiếu actual nước | Không xác nhận actual total 1.000 kg |
| **DOC-NEG-05** | Sửa order component sau GI nhưng không có approval | Ngăn hoặc flag change sau posting theo governance |

Sau lỗi phải tra **process order, reservation, material document, reference và log MES/PI** nếu tích hợp. **Không chạy lại goods issue khi chưa kiểm có posting trước đó**, vì một thông báo lỗi giao diện không chứng minh transaction chưa commit.

## 12. Ma trận test đầy đủ cho buổi nghiệm thu

| Test ID | Nhóm | Mục tiêu | Expected/Acceptance |
|---|---|---|---|
| **REC-01** | Recipe | CT-02 có hiệu lực từ 18/06 | Đúng công thức dùng ngày 20/06 cho ME-20 |
| **REC-02** | Master/order | Đối chiếu 200/800 chuẩn với 250/750 đề xuất | Rule/approval rõ, không tự sửa toàn cục |
| **BAT-01** | Batch/QM | NL-40 assay **40%** | Có kết quả QM đúng batch/material và phê duyệt |
| **BAT-02** | Shelf life | NL-40 đến hạn **30/06** | Còn hạn tại 20/06, các kiểm soát khác được xác minh |
| **BAT-03** | Rejection | NL-39 hết hạn **19/06** | Không được cấp |
| **BAT-04** | Rejection | NL-41 chưa được duyệt | Không được cấp |
| **BAT-05** | Stock | Kiểm lượng khả dụng NL-40 | Đủ 250 kg nếu được đánh dấu ready; nếu thiếu thì BLOCKED |
| **ACT-01** | Potency | 200×50% = 100 kg hoạt chất | PASS |
| **ACT-02** | Compensation | 100/40% = **250 kg** | PASS |
| **ACT-03** | Water | 1.000 − 250 = **750 kg** | PASS |
| **ACT-04** | Tank | 250 + 750 = **1.000 kg** | Không vượt giới hạn |
| **ACT-05** | Negative | 200 kg ở 40% | Thiếu 20 kg hoạt chất; không release theo đề |
| **ACT-06** | Negative | 250 kg raw + 800 kg water | Vượt 50 kg; không chấp nhận |
| **UOM-01** | Weigh ticket | 250.000 g = **250 kg** | So target chênh 0 kg |
| **UOM-02** | Negative | 250.000 kg/250 g do sai đơn vị | Phát hiện, không post sai |
| **ORD-01** | Process order | Gắn NL-40 vào order của mẻ ME-20 | Batch/phase/order reference thực tế chính xác |
| **ORD-02** | Reservation/PI | Target raw 250, water750 | Có approved instruction và correct UoM |
| **MAT-01** | Material document | Actual issue raw | Đối chiếu batch và amount thật; **PENDING nếu chưa có chứng từ** |
| **MAT-02** | Consumption | Interface gửi lặp | Không có GI 250 kg lần thứ hai |
| **WAT-01** | Water record | Actual water charge | Có chứng cứ thực; **PENDING nếu chưa có** |
| **MASS-01** | Mass balance | 600+300+60+40 | **1.000 kg**, không bỏ phụ phẩm |
| **QM-01** | Output stock | A2 200 kg chưa kiểm đạt | Không đưa vào unrestricted-use trước UD |
| **GOV-01** | Governance | Phê duyệt thay đổi lượng cấp theo batch | Có user/time, version, source assay và quyết định |

**Đọc expected vs actual theo từng test.** Những dòng có trạng thái **PENDING** không trở thành PASS chỉ nhờ phép tính; tình huống chỉ cung cấp phiếu cân nguyên liệu, chưa cung cấp actual goods issue hoặc cân nước.

## 13. Hồ sơ bằng chứng nên lập

### 13.1. Bảng hồ sơ truy vết

| Evidence ID | Nguồn chứng cứ | Trường phải có |
|---|---|---|
| **EV-01** | Recipe/bộ công thức CT-02 | Valid-from 18/06, baseline 200 kg/50%, water800, target1.000 |
| **EV-02** | ME-20 process order | Order, plant/date, phase/component, batch được chọn |
| **EV-03** | QM inspection/COA NL-40 | Assay40%, status đã duyệt, material/batch/plant |
| **EV-04** | Batch SLED và status | NL-40 hạn30/06; NL-39 hạn19/06; NL-41 chưa duyệt |
| **EV-05** | Workpaper compensation | 100/0,40=250; water750; 250+750=1.000 |
| **EV-06** | Approval/change log | Ai duyệt, áp cho mẻ ME-20, không thay toàn cục |
| **EV-07** | Scale ticket | NL-40, 250.000 g, order/time, đổi ra250kg |
| **EV-08** | MM stock/reservation | NL-40 unrestricted quantity, storage location, kế hoạch cấp |
| **EV-09** | Goods issue material document | Chỉ điền khi đã post: actual batch/quantity, movement, order |
| **EV-10** | Water weigh/phase record | Chỉ điền khi có actual: nước750kg hay chênh lệch |
| **EV-11** | Process/MES log | Message ID, source reference, xử lý trùng nếu có |
| **EV-12** | Output mass balance | Đồng sản phẩm, phụ phẩm, hao hụt trong cùng ME-20 |

Phải lưu **mã lô cùng mã vật tư**, đơn vị, ngày giờ và nguồn thông tin. Ảnh chụp batch master không thay thế kết quả assay QM; ảnh process order chỉ có reservation cũng không thay thế goods issue. Nếu thiếu EV-09/EV-10 thì kết luận đúng là **“kế hoạch và phiếu cân nguyên liệu khớp; chưa có đủ chứng cứ đóng actual charging”**.

### 13.2. Mẫu log kiểm chứng

~~~text
Process / Practice Context: nha-may / ME-20
Plant                    : NM01 (mã giả lập)
Production Date          : 20/06/2026
Recipe                   : CT-02, valid from 18/06
Recipe standard          : 200 kg raw @ 50% + 800 kg water
Target active            : 100 kg
Chosen raw batch         : NL-40
QM assay                 : 40%, approved
SLED                     : 30/06/2026
Rejected batches         : NL-39 expired 19/06; NL-41 not approved
Corrected target         : NL-40 250 kg + water 750 kg
Tank limit               : 1,000 kg
Raw weigh ticket         : 250,000 g = 250 kg
Raw target vs weigh      : 0 kg difference
Raw actual GI            : [not supplied in case; obtain SAP document]
Water actual charge      : [not supplied; obtain measurement]
Batch available stock    : [not supplied; verify MM]
Approval                 : [user, time, reference]
Validation               : [test IDs, expected, actual]
Decision                 : [PASS / FAIL / BLOCKED + reason]
~~~

Không tự chèn số document hoặc chữ ký thật vào các placeholder. Nếu nhóm vận hành cần truyền phiếu cân sang MES/ERP, dùng **reference hoặc correlation ID** theo chính sách và che dữ liệu nhạy cảm khi chia sẻ hồ sơ.

## 14. Phân loại sai lệch và hướng xử lý có phê duyệt

| Triệu chứng | Khả năng gốc | Trước khi xử lý phải kiểm |
|---|---|---|
| Recipe hiện 200 kg dù chọn NL-40 40% | Hệ thống chưa có/không kích hoạt active ingredient calculation | Recipe version, component formula, batch assay derivation |
| Lô NL-39 vẫn hiện để chọn | Batch search strategy không chặn SLED hoặc danh sách chưa lọc | Hạn 19/06, ngày cấp, rule SLED/stock status |
| Lô NL-41 có thể issue | QM stock status/usage decision chưa được áp đúng | Inspection lot, batch restriction, MM stock type |
| 250 kg raw và 800 kg water | Quên bù trừ khối lượng nước | Approved instruction, tank capacity |
| Phiếu 250.000 g nhưng SAP ghi 250.000 kg | Sai UoM hoặc giao tiếp chuyển đơn vị | Base UoM, unit conversion, interface mapping |
| Raw GI 200 kg thay vì 250 | Reservation cũ chưa hiệu chỉnh hoặc người cấp theo recipe standard | Order component, actual document, approval |
| Raw GI 500 kg | Interface/confirmation gửi lặp hoặc goods issue lặp | Document IDs, business references, reversal status |
| Batch trên GI khác batch trên phiếu cân | Scan sai, thay lô sau cân hoặc sai master | Material/batch/plant, weigh ticket, GI line |
| Có đúng 250 kg nguyên liệu nhưng nước thực chưa rõ | Chưa có cân/flowmeter/confirmation nước | Water actual record; không đánh dấu hoàn tất |
| Tổng vật chất đầu ra thiếu 60 kg | Phiếu phụ phẩm PP-20 bị bỏ, theo nhánh bài học | Byproduct document, output/hao hụt, không cấp bù raw |
| Một sản phẩm đang chờ QM nhưng được báo “usable” | Stock release/usage decision sai | A2 200 kg, QM hold và stock type |
| Cố sửa nồng độ NL-40 lên 50% để qua test | Sai dữ liệu lab/master | QC retest có phê duyệt; không tự sửa assay |

**Phân biệt loại sửa:** sửa recipe/order target, sửa master/quality status, reversal goods movement và correction MES message là những thao tác có thẩm quyền và side effect khác nhau. Không tự chỉnh số dư kho hoặc nồng độ lab để khiến màn hình hết cảnh báo.

## 15. Bài tập tự luyện theo đúng mẻ ME-20

**Dữ kiện của bài tập** được giữ từ nhánh **ME-20** trong PRACTICE_CONTEXT_ID **nha-may**. Ngày **20/06/2026**, công thức **CT-02** có hiệu lực từ **18/06**; bồn cho tối đa **1.000 kg**. Công thức chuẩn cần **200 kg nguyên liệu 50% + 800 kg nước**. Lô nguyên liệu **NL-40** có nồng độ thực **40%**, kiểm nghiệm đạt và hạn **30/06**. Lô **NL-39** hết hạn **19/06**, **NL-41** chưa được duyệt. Phiếu cân nguyên liệu ghi **250.000 g**. Dữ liệu **không đưa số actual goods issue của SAP và không đưa phiếu cân nước**.

### Đề bài

1. Tính **khối lượng hoạt chất mục tiêu** và **nồng độ hoạt chất lý thuyết** của mẻ chuẩn.
2. Khi chọn NL-40, tính **lượng raw**, **nước**, tổng vào bồn và mức chênh so với recipe standard.
3. Kiểm **250.000 g** trên phiếu cân tương đương bao nhiêu kg và lệch mục tiêu bao nhiêu kg.
4. Nếu giữ 200 kg NL-40 và 800 kg nước, thực có bao nhiêu hoạt chất, thiếu bao nhiêu và nồng độ mẻ bao nhiêu?
5. Nếu cấp NL-40 **250 kg** nhưng vẫn cấp nước **800 kg**, tổng bao nhiêu và vượt bồn bao nhiêu?
6. Trong ba lô NL-39/NL-40/NL-41, lô nào được **đề xuất chọn** và cần kiểm thêm điều kiện gì trước goods issue?
7. Có thể kết luận **“đã xuất 250 kg NL-40 và cấp 750 kg nước”** chỉ từ công thức và phiếu cân 250.000 g không? Vì sao?
8. Khi dùng output của **cùng ME-20**, sản phẩm SP-A 600 kg, SP-B 300 kg, phụ phẩm PP-20 60 kg, hao hụt 40 kg: total mass balance là bao nhiêu? Nếu thiếu ghi nhận PP-20, nên làm gì?

<details>
<summary>Đáp án để tự đối chiếu</summary>

**1.** Hoạt chất chuẩn = \(200\times50\%=100\) kg. Với mẻ 1.000 kg, nồng độ lý thuyết = \(100/1.000=10\%\).

**2.** Raw NL-40 = \(100/0{,}40=\mathbf{250}\) kg; nước = \(1.000-250=\mathbf{750}\) kg. Tổng 1.000 kg, không vượt bồn. So với chuẩn: raw **+50 kg**, nước **−50 kg**, tổng **không đổi**, hoạt chất **không đổi**.

**3.** \(250.000\ \mathrm{g}/1.000=\mathbf{250\ kg}\). Lệch lượng mục tiêu raw = \(250-250=0\) kg, nhưng đây là **phiếu cân**, không phải bằng chứng đã post goods issue.

**4.** Hoạt chất = \(200\times40\%=80\) kg, thiếu **20 kg**. Tổng vẫn 1.000 kg, nồng độ hoạt chất lý thuyết **8%**, không đạt yêu cầu.

**5.** Tổng = \(250+800=\mathbf{1.050\ kg}\), vượt công suất bồn **50 kg**. Dù hoạt chất 100 kg, không được coi cấu hình/cấp phát này là đạt.

**6.** Chọn **NL-40** theo dữ kiện vì QM đã đạt, 20/06 còn trước hạn 30/06. **NL-39 quá hạn** từ 19/06, **NL-41 chưa được duyệt**. Trước issue vẫn cần kiểm **material/batch/plant, QM usage decision, stock type/unrestricted quantity ≥ 250 kg, batch restriction, thời hạn còn lại theo policy, reservation**.

**7. Không.** Tình huống chỉ cung cấp **weigh slip raw 250.000 g**; không cung cấp **MM goods issue**, số chứng từ material, chứng cứ đưa vào bồn và nước thực cân/flowmeter. Chỉ kết luận **kế hoạch và phiếu cân nguyên liệu khớp**, còn actual consumption/water cần xác minh.

**8.** Tổng = **600+300+60+40=1.000 kg**, bằng input mục tiêu. Nếu thiếu phiếu phụ phẩm, chỉ giải thích được **940 kg**, thiếu **60 kg** đầu ra; kiểm và ghi đúng phụ phẩm **PP-20**, không cấp thêm 60 kg NL-40 hoặc tăng giả số đồng sản phẩm. Trạng thái QM của SP-A A2 200 kg cần xử lý riêng, không gán thành unrestricted khi chưa được duyệt.

</details>

## 16. Checklist nghiệm thu thực hành

| Điều kiện | Yêu cầu PASS |
|---|---|
| Đúng scope | **nha-may / NM01 / ME-20 / 20/06/2026** |
| Recipe | **CT-02**, hiệu lực từ **18/06**, đúng phiên bản đã dùng trên order |
| Công thức chuẩn | **200 kg × 50% + 800 kg nước** |
| Active target | **100 kg**, không bị giảm vì đổi lô |
| Batch được chọn | **NL-40**, assay **40%** có nguồn QM |
| Batch loại trừ | NL-39 hết hạn 19/06, NL-41 chưa duyệt |
| Hạn NL-40 | 30/06; kiểm thêm min remaining shelf life nếu doanh nghiệp có |
| Stock MM | NL-40 có đủ quantity/status để cấp **250 kg** hoặc ghi blocker |
| Corrected raw target | **250 kg**, có tính toán và approval |
| Corrected water target | **750 kg**, không giữ 800 kg |
| Tank capacity | **250+750=1.000 kg**, không vượt bồn |
| Phiếu cân | **250.000 g = 250 kg**, đúng batch/order |
| Actual raw goods issue | Có material document/PI confirmation hợp lệ mới được ghi PASS |
| Actual water | Có weigh/flowmeter/phase record hợp lệ mới được ghi PASS |
| Truy vết | Recipe → batch/QM → order → ticket → GI/PI → result |
| Anti-duplicate | Không ghi hai lần cùng phiếu cân/consumption reference |
| Mass balance | 600+300+60+40=1.000 trong nhánh ME-20 |
| Governance | Người duyệt, test cases, exception và hậu kiểm rõ ràng |

## 17. Kết luận và tài liệu tham khảo

Khi **nồng độ nguyên liệu thực tế khác nồng độ chuẩn**, bài toán PP-PI phải giải đồng thời **ba điều kiện**: **đủ khối lượng hoạt chất**, **không vượt công suất bồn**, và **batch được phép sử dụng**. Với ME-20, công thức chuẩn \(200\times50\%=100\) kg hoạt chất; chọn NL-40 ở 40% dẫn đến **250 kg NL-40 + 750 kg nước = 1.000 kg**, phiếu cân **250.000 g** đúng bằng 250 kg. **NL-39 hết hạn** và **NL-41 chưa được duyệt** phải bị loại. Kết luận actual chỉ có giá trị khi **QM, stock MM, process order, phiếu cân và goods issue/PI records** được đối chiếu nhất quán.

Tra cứu **SAP Help Portal** (https://help.sap.com) theo phiên bản/edition đang triển khai: *Production Planning for Process Industries (PP-PI)*, *Master Recipes and Process Orders*, *Production Versions and Bills of Material*, *Batch Management and Batch Determination*, *Batch Classification and Batch-Specific Units of Measure*, *Quality Management – Inspection Lots and Usage Decisions*, *Shelf Life Expiration Date Checks*, *Process Management/PI Sheets and XSteps*, *Goods Movements for Process Orders*, *Material Documents and Reversals*. Nếu hệ thống chưa có tự động bù assay theo batch, phải thiết kế bổ sung hoặc thao tác theo **quy trình được phê duyệt**, không suy diễn đó là khả năng mặc định của mọi cấu hình SAP.
