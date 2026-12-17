# Kiểm tra tồn kho cả số lượng lẫn giá trị theo cấp cần quản lý

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, kiểm tra tồn kho là một phần của migration, cutover và nghiệm thu dữ liệu. Dự án phải chứng minh số lượng hàng được chuyển đúng, giá trị tồn kho được ghi nhận đúng, các chiều quản lý được bảo toàn và số liệu có thể đối chiếu với sổ kho, kế toán và kết quả kiểm kê.

Chỉ đối chiếu tổng giá trị tồn kho là chưa đủ. Hai kho có thể bị hoán đổi số lượng hoặc hai mặt hàng có thể bị gán nhầm nhưng tổng toàn công ty vẫn cân. Ngược lại, số lượng có thể đúng nhưng giá trị sai do đơn giá, phương pháp định giá, tiền tệ hoặc thời điểm ghi nhận không nhất quán.

Bài này hướng dẫn kiểm tra đồng thời:

- **Số lượng:** lượng tồn theo đơn vị cơ sở, trạng thái, kho/vị trí và các chiều theo dõi cần thiết.
- **Giá trị:** giá trị tồn theo phương pháp định giá, tiền tệ, tài khoản và kỳ kế toán.
- **Cấp quản lý:** từ tổng pháp nhân/nhà máy đến kho, vị trí, mặt hàng, lô/serial hoặc chiều chi tiết được ERP cấu hình.
- **Tính nhất quán:** tổng cấp cha bằng tổng các cấp con trong cùng phạm vi và cùng thời điểm.
- **Bằng chứng:** source snapshot, target report, mapping, chênh lệch, người xử lý và sign-off.

Kết quả cần đạt là một bộ đối soát có thể trả lời: hàng nào, ở đâu, thuộc trạng thái nào, số lượng bao nhiêu, giá trị bao nhiêu, chênh lệch nằm ở cấp nào và ai có thẩm quyền xác nhận.

## 2. Phân biệt các loại kiểm tra tồn kho

| Loại kiểm tra | Câu hỏi cần trả lời | Nguồn đối chiếu |
|---|---|---|
| Đối soát migration | Dữ liệu tồn từ hệ thống nguồn đã được chuyển đúng sang ERP đích chưa? | Source snapshot, mapping, staging/load log và target stock ledger. |
| Đối soát sổ kho | Số lượng ghi nhận trên các chứng từ có khớp số dư tồn kho không? | Receipt, issue, transfer, adjustment và stock balance. |
| Kiểm kê thực tế | Số lượng vật lý đếm được có khớp số hệ thống không? | Phiếu kiểm kê, biên bản đếm và stock ledger tại thời điểm khóa. |
| Đối soát giá trị | Giá trị tồn kho có khớp subledger và tài khoản GL không? | Inventory valuation, cost layers, journal và trial balance. |
| Đối soát phân cấp | Tổng tại cấp pháp nhân/kho có khớp tổng chi tiết mặt hàng/vị trí/lô không? | Báo cáo tổng hợp và báo cáo chi tiết cùng bộ lọc. |

Các phép kiểm tra liên quan nhưng không thay thế nhau. Migration có thể chuyển đúng số liệu nguồn trong khi kiểm kê thực tế vẫn phát hiện thiếu hàng; hoặc số lượng kho đúng nhưng GL chưa được cập nhật. Báo cáo nghiệm thu phải ghi rõ đang xác nhận loại kiểm tra nào.

## 3. Xác định cấp quản lý và hạt dữ liệu đối soát

Trước khi so sánh, cần thống nhất **grain** — mức chi tiết của một dòng dữ liệu. Nếu nguồn tổng hợp theo kho nhưng đích theo kho, mặt hàng và lô, phải xác định cách tổng hợp hoặc drill-down để so sánh cùng mức.

### 3.1. Các chiều tồn kho thường gặp

| Chiều | Ví dụ | Câu hỏi quản lý |
|---|---|---|
| Pháp nhân/company | Công ty hoặc legal entity | Tồn thuộc sổ sách pháp nhân nào? |
| Nhà máy/site | Plant hoặc site | Tồn được quản lý ở cơ sở nào? |
| Kho/storage location | Kho nguyên liệu, kho thành phẩm | Hàng nằm trong kho nào? |
| Vị trí/bin | Kệ, ô, khu vực | Hàng nằm chính xác ở đâu? |
| Mặt hàng/item | Mã sản phẩm/vật tư | Tồn của mặt hàng nào? |
| Biến thể | Size, màu, model hoặc cấu hình | Có cần tách biến thể không? |
| Lô/batch | Lot number | Hàng thuộc lô nào, hạn dùng nào? |
| Serial | Serial number | Từng đơn vị riêng lẻ đang ở trạng thái nào? |
| Trạng thái tồn | Unrestricted, quality, blocked, in transit | Có được phép sử dụng/xuất bán không? |
| Chủ sở hữu | Own stock, consignment hoặc hàng của bên khác | Hàng có thuộc quyền sở hữu của doanh nghiệp không? |
| Đơn vị tính | Base UoM, transaction UoM | Số lượng được lưu và quy đổi theo đơn vị nào? |
| Chiều định giá | Valuation area/type, cost layer | Giá trị được tính và ghi sổ ở phạm vi nào? |

Không phải ERP nào cũng dùng mọi chiều trên hoặc đặt tên giống nhau. Cần xác định cấp thực tế từ cấu hình, data dictionary và chính sách quản lý kho của doanh nghiệp.

### 3.2. Chọn cấp đối soát

Nên lập ma trận yêu cầu theo từng miền:

- Cấp bắt buộc để ghi nhận và báo cáo tài chính.
- Cấp bắt buộc để quản lý vận hành, cấp phát và kiểm kê.
- Cấp bắt buộc do lô, serial, hạn dùng hoặc truy xuất nguồn gốc.
- Cấp chỉ dùng để phân tích, không phải khóa lưu trữ tồn.

Ví dụ, doanh nghiệp có thể đối soát tổng pháp nhân → nhà máy → kho → mặt hàng; riêng hàng quản lý theo lô cần drill-down thêm đến batch. Nếu hệ thống không quản lý bin hoặc serial, không tự tạo cấp giả để làm báo cáo có vẻ chi tiết hơn.

### 3.3. Không suy diễn ý nghĩa của khóa ghép

Trong dữ liệu thực hành của bài, khóa đích được cung cấp là **PL1/K01/M01/L01**. Đây là khóa ghép cần được giữ nguyên để đối chiếu. Phụ lục không giải nghĩa từng đoạn PL1, K01, M01 và L01, vì vậy phải tra data dictionary/cấu hình đích trước khi gán nhãn từng cấp. Không tự kết luận đoạn nào là nhà máy, kho, mặt hàng hay lô chỉ dựa trên hình thức mã.

## 4. Phạm vi, thời điểm chốt và điều kiện so sánh

Hai báo cáo chỉ có thể so sánh khi cùng phạm vi và cùng thời điểm. Trước khi chạy đối soát, phải khóa các thông tin:

- Pháp nhân, nhà máy, kho, vị trí, mặt hàng và trạng thái tồn nằm trong phạm vi.
- Ngày/giờ snapshot, timezone và quy tắc cut-off.
- Đơn vị tính cơ sở và hệ số quy đổi.
- Tiền tệ, phương pháp định giá, kỳ kế toán và tài khoản liên quan.
- Hàng thuộc sở hữu doanh nghiệp, hàng ký gửi, hàng đi đường và hàng bị giữ.
- Các chứng từ đang xử lý tại thời điểm chốt.

### 4.1. Cut-off và khóa giao dịch

Tại thời điểm chốt:

1. Dừng hoặc kiểm soát các giao dịch nhập, xuất, chuyển kho và điều chỉnh trong phạm vi.
2. Dừng job nền, interface và thiết bị có thể tạo movement ngoài dự kiến.
3. Ghi nhận giao dịch đang chờ, hàng đang nhận/giao và hàng đi đường.
4. Chụp số dư nguồn theo cùng timestamp và lưu snapshot ID.
5. Xác nhận bản sao lưu/khả năng phục hồi theo kế hoạch.
6. Ghi lại giao dịch ngoại lệ phát sinh sau cut-off để xử lý riêng, không tự cộng vào snapshot.

Nếu vẫn có giao dịch phát sinh trong lúc trích xuất, phải xác định cơ chế delta hoặc khoảng thời gian khóa; không so sánh một báo cáo trước giao dịch với báo cáo kia sau giao dịch.

### 4.2. So sánh cùng điều kiện

Trước khi kết luận chênh lệch, kiểm tra:

- Cùng pháp nhân và phạm vi tổ chức.
- Cùng mã hàng và các chiều phân biệt.
- Cùng trạng thái tồn và chủ sở hữu.
- Cùng base UoM hoặc đã quy đổi theo mapping được duyệt.
- Cùng tiền tệ, kỳ và phương pháp định giá.
- Cùng thời điểm cut-off và chính sách bao gồm/exclude hàng đi đường.

Chênh lệch do bộ lọc khác nhau không phải là sai lệch dữ liệu; đó là lỗi thiết kế báo cáo hoặc thiết lập phạm vi so sánh.

## 5. Đối soát số lượng tồn kho

### 5.1. Công thức biến động số lượng

Theo một phạm vi tồn nhất quán:

\[
Q_{\text{cuối}} =
Q_{\text{đầu}}
+Q_{\text{nhập}}
+Q_{\text{chuyển vào}}
+Q_{\text{hoàn trả}}
+Q_{\text{thành phẩm}}
-Q_{\text{xuất}}
-Q_{\text{chuyển ra}}
-Q_{\text{tiêu hao}}
-Q_{\text{giao khách}}
\pm Q_{\text{điều chỉnh}}
\]

Đây là khung tổng quát; phải điều chỉnh theo loại kho và quy trình. Chuyển kho nội bộ trong cùng phạm vi tổng hợp phải triệt tiêu giữa chuyển vào và chuyển ra. Nếu hai đầu chuyển nằm ngoài hai phạm vi khác nhau, mỗi báo cáo chỉ ghi một phía.

Khi lập công thức cho một báo cáo cụ thể, các nhóm movement phải loại trừ lẫn nhau. Ví dụ, nếu Goods Issue đã bao gồm giao khách và tiêu hao sản xuất thì không trừ các nhóm con lần thứ hai. Hãy lập bảng phân loại movement type vào đúng một nhóm cộng/trừ trước khi tính.

### 5.2. Các nguồn cần so

- Stock balance/on-hand theo từng chiều.
- Goods receipt và goods issue.
- Stock transfer và hàng đang vận chuyển.
- Return, production receipt, component consumption.
- Inventory adjustment và kết quả kiểm kê.
- Lô/serial, trạng thái chất lượng và hàng bị khóa.
- Đơn vị tính giao dịch và quy đổi về base UoM.

### 5.3. Chênh lệch số lượng

Quy ước nhất quán:

\[
\Delta Q = Q_{\text{đích}}-Q_{\text{nguồn}}
\]

- \(\Delta Q=0\): số lượng khớp ở grain và phạm vi đã chọn.
- \(\Delta Q>0\): đích cao hơn nguồn.
- \(\Delta Q<0\): đích thấp hơn nguồn.

Nếu so với kiểm kê thực tế, phải ghi rõ chiều khác:

\[
\Delta Q_{\text{kiểm kê}} =
Q_{\text{đếm thực tế}}-Q_{\text{hệ thống}}
\]

Không dùng lẫn hai công thức vì một công thức so migration source–target, công thức còn lại so physical count–system balance.

### 5.4. Kiểm tra UoM

Nếu nguồn quản lý theo thùng còn đích quản lý theo chiếc, phải quy đổi bằng hệ số đã được duyệt theo từng mặt hàng:

\[
Q_{\text{base}}=Q_{\text{transaction}}\times F_{\text{to base}}
\]

Kiểm tra hệ số, chiều quy đổi, số lẻ, độ chính xác và cách làm tròn. Không tự làm tròn số lượng để che sai lệch; nếu mặt hàng chỉ nhận nguyên thùng, hệ thống phải kiểm tra bội số theo chính sách.

## 6. Đối soát giá trị tồn kho

### 6.1. Giá trị không chỉ là số lượng nhân một đơn giá

Với dữ liệu đơn giản, có thể tính:

\[
V=Q\times C
\]

Trong đó \(Q\) là số lượng và \(C\) là đơn giá định giá tương ứng. Tuy nhiên, ERP có thể định giá theo FIFO, bình quân di động, bình quân kỳ, giá tiêu chuẩn hoặc nhận diện đích danh. Khi đó giá trị tồn có thể gồm nhiều lớp giá, chi phí mua, chi phí phân bổ, chênh lệch sản xuất và điều chỉnh định giá. Không được tự lấy một đơn giá hiển thị để tính lại toàn bộ tồn nếu phương pháp định giá không cho phép.

### 6.2. Công thức biến động giá trị

Một khung tổng quát:

\[
V_{\text{cuối}} =
V_{\text{đầu}}
+V_{\text{nhập}}
+V_{\text{chi phí phân bổ}}
+V_{\text{thành phẩm}}
-V_{\text{xuất/giá vốn}}
-V_{\text{tiêu hao}}
\pm V_{\text{điều chỉnh/định giá}}
\]

Các khoản chuyển kho trong cùng phạm vi định giá thường không làm thay đổi tổng giá trị toàn phạm vi, nhưng có thể chuyển giá trị giữa kho hoặc valuation area. Cần xác định quy tắc kế toán và cấu hình ERP.

Tương tự công thức số lượng, các nhóm giá trị xuất, giá vốn và tiêu hao phải được phân loại theo bút toán thực tế để không trừ trùng một movement. Không cộng đồng thời giá trị issue và giá vốn nếu đó là hai cách diễn đạt cùng một lần xuất kho.

### 6.3. Các yếu tố ảnh hưởng giá trị

- Giá mua, chiết khấu, phụ phí và landed cost.
- Phương pháp định giá và cost layer.
- Đơn vị tính, hệ số quy đổi và precision.
- Tiền tệ, tỷ giá và ngày hiệu lực.
- Chi phí sản xuất, overhead, yield và variance.
- Hàng hỏng, giảm giá trị, dự phòng hoặc write-off.
- Giá trị hàng đi đường, hàng ký gửi và quyền sở hữu.
- Thời điểm ghi nhận và kỳ kế toán.

### 6.4. Chênh lệch giá trị

Quy ước:

\[
\Delta V=V_{\text{đích}}-V_{\text{nguồn}}
\]

Phải phân tích theo mặt hàng, kho, valuation area, currency và tài khoản. Tổng toàn công ty khớp nhưng một mặt hàng bị định giá nhầm vẫn là lỗi cần xử lý.

## 7. Đối soát theo cấp: từ tổng hợp đến chi tiết

### 7.1. Kiểm tra từ trên xuống và từ dưới lên

**Từ trên xuống (top-down):**

1. So tổng tồn theo pháp nhân hoặc phạm vi kế toán.
2. Drill-down tới nhà máy/site.
3. Drill-down tới kho/storage location.
4. Drill-down tới mặt hàng.
5. Với hàng có theo dõi chi tiết, tiếp tục tới vị trí, lô, serial và trạng thái.

**Từ dưới lên (bottom-up):**

1. Kiểm tra từng bản ghi ở grain thấp nhất cần quản lý.
2. Tổng hợp theo mặt hàng/kho.
3. Tổng hợp theo nhà máy/pháp nhân.
4. So tổng hợp với báo cáo nguồn, subledger và GL.

Hai hướng phải cho kết quả nhất quán. Top-down tìm nơi tổng lệch; bottom-up xác định dòng nào gây lệch.

### 7.2. Quy tắc cộng gộp

- Chỉ cộng các dòng cùng đơn vị cơ sở, tiền tệ, trạng thái và phạm vi định giá.
- Mỗi dòng chi tiết chỉ được tính một lần.
- Không cộng đồng thời dòng tổng cha và các dòng con đã nằm trong tổng cha.
- Không gộp hàng thuộc sở hữu khác nhau hoặc trạng thái không tương đương nếu nghiệp vụ yêu cầu tách.
- Khi drill-down, giữ khóa cha/con và filter nhất quán.
- Tổng các cấp con phải bằng cấp cha trong cùng snapshot, trừ chênh lệch làm tròn được giải thích và phê duyệt.

### 7.3. Báo cáo phân cấp tối thiểu

| Cấp báo cáo | Số lượng | Giá trị | Kiểm tra |
|---|---:|---:|---|
| Pháp nhân | Tổng base UoM | Tổng theo tiền tệ/sổ | So với tổng các nhà máy và GL. |
| Nhà máy | Tổng theo nhà máy | Tổng theo valuation area | So với các kho con. |
| Kho | Tổng theo kho/trạng thái | Tổng giá trị kho | So với mặt hàng và vị trí. |
| Mặt hàng | Tổng theo base UoM | Giá trị theo phương pháp định giá | So với item ledger/cost layer. |
| Lô/serial/vị trí | Lượng chi tiết | Giá trị nếu ERP định giá ở cấp đó | So với tracking và kiểm kê. |

Không phải hệ thống nào cũng định giá ở cấp bin/serial. Nếu giá trị chỉ được quản lý ở cấp mặt hàng hoặc valuation area, báo cáo chi tiết hơn cần phân biệt rõ giá trị được phân bổ để phân tích với giá trị sổ sách chính thức.

## 8. Đối soát tồn kho với sổ cái kế toán

Inventory subledger theo dõi chi tiết tồn; General Ledger (GL) ghi nhận giá trị kế toán theo tài khoản và kỳ. Hai bên cần đối chiếu theo cùng nguyên tắc ghi nhận.

### 8.1. Các bước

1. Xác định tài khoản tồn kho, tài khoản hàng đi đường, hàng gửi bán và tài khoản điều chỉnh theo chart of accounts.
2. Lấy báo cáo valuation/subledger tại thời điểm chốt.
3. Lấy số dư GL theo pháp nhân, tài khoản, kỳ và tiền tệ.
4. Xác định bút toán đang chờ, chưa chuyển sổ hoặc đã ghi nhận sau snapshot.
5. Đối chiếu tổng giá trị và drill-down theo tài khoản/nhóm hàng/valuation class.
6. Phân tích chênh lệch, xác định nguồn phát sinh và owner.
7. Chỉ điều chỉnh bằng chứng từ hoặc journal được phê duyệt; không sửa trực tiếp số dư để ép khớp.

### 8.2. Các nguyên nhân chênh lệch thường gặp

- Movement đã cập nhật kho nhưng accounting document chưa ghi sổ.
- Bút toán GL thủ công không có liên kết subledger.
- Sai mapping tài khoản hoặc valuation class.
- Chênh lệch thời điểm cut-off.
- Sai UoM, tỷ giá hoặc làm tròn.
- Hàng đi đường/consignment bị đưa vào sai phạm vi sở hữu.
- Điều chỉnh kiểm kê chưa được phê duyệt hoặc ghi sổ.

Nếu số lượng đúng nhưng giá trị sai, tập trung kiểm tra định giá, cost layer, tài khoản và tỷ giá. Nếu giá trị tổng đúng nhưng phân bổ theo mặt hàng/kho sai, phải sửa mapping/valuation assignment ở cấp chi tiết, không chấp nhận chỉ vì GL tổng cân.

## 9. Cutover, hàng đang vận chuyển và giao dịch ngoại lệ

Tại thời điểm chuyển đổi, cần xác định cách xử lý:

- Goods receipt đã nhận vật lý nhưng chưa ghi nhận hệ thống.
- Goods issue đã giao nhưng chưa ghi nhận.
- Transfer đã xuất ở kho đi nhưng chưa nhận ở kho đến.
- Hàng đang vận chuyển, hàng ký gửi và hàng thuộc bên thứ ba.
- Hàng bị giữ kiểm tra chất lượng hoặc blocked.
- Return, scrap, sản xuất dở dang và tiêu hao chưa hoàn tất.
- Giao dịch offline phát sinh sau snapshot.

Mỗi loại cần quy tắc cut-off, chủ sở hữu, chứng từ tham chiếu và cách tránh ghi nhận hai lần. Đối với giao dịch phát sinh sau snapshot, ghi nhận riêng theo quy trình delta/ngoại lệ được duyệt; không cộng ngược vào ảnh chốt ban đầu.

## 10. Xử lý chênh lệch và ngoại lệ tồn kho

### 10.1. Phân loại chênh lệch

| Nhóm | Ví dụ | Hướng điều tra |
|---|---|---|
| Key mismatch | Sai nhà máy/kho/mặt hàng/lô hoặc khóa ghép. | Kiểm tra mapping và cross-reference. |
| Quantity mismatch | Thiếu/thừa lượng, sai UoM hoặc movement. | Kiểm tra chứng từ, cut-off và hệ số. |
| Value mismatch | Đúng lượng nhưng sai giá trị. | Kiểm tra định giá, cost layer, currency và account. |
| Status/ownership mismatch | Hàng blocked hoặc consignment bị phân loại sai. | Kiểm tra stock type, quyền sở hữu và trạng thái. |
| Timing mismatch | Movement nằm khác kỳ hoặc khác snapshot. | Kiểm tra timestamp, timezone và posting date. |
| Duplicate/missing | Dòng bị nạp hai lần hoặc bỏ sót. | Kiểm tra source key, target key, batch và rerun. |
| UoM/rounding | Sai hệ số hoặc làm tròn. | Kiểm tra base UoM, precision và quy tắc. |

### 10.2. Quy trình xử lý

1. Ghi discrepancy ID, source key, target key, snapshot và mapping version.
2. Xác định cấp đầu tiên xuất hiện chênh lệch.
3. Phân biệt lỗi dữ liệu, mapping, quy trình, định giá hay thời điểm.
4. Tính ảnh hưởng số lượng và giá trị; xác định các giao dịch phụ thuộc.
5. Giao đúng data owner/kho/kế toán/IT để đề xuất xử lý.
6. Xin phê duyệt theo mức độ và thẩm quyền.
7. Sửa nguồn/mapping hoặc tạo chứng từ điều chỉnh hợp lệ.
8. Chạy lại có kiểm soát, đối soát và lưu bằng chứng.

Không tự sửa số lượng/giá trị trong ERP đích để làm cho báo cáo khớp khi chưa tìm được nguyên nhân. Nếu phải giữ ngoại lệ, cần người có thẩm quyền chấp thuận, giới hạn phạm vi và kế hoạch xử lý.

## 11. Bộ báo cáo và bằng chứng đối soát

Một gói đối soát tồn kho nên có:

- Source snapshot ID, thời điểm, timezone và filter.
- Target extract ID, environment, run ID và phiên bản ERP.
- Mapping/UoM/crosswalk version và valuation configuration.
- Báo cáo số lượng theo từng cấp và stock status.
- Báo cáo giá trị theo từng cấp, tiền tệ, valuation area và tài khoản.
- Báo cáo chênh lệch source–target và physical count–system nếu có.
- Danh sách movement/open transaction/hàng đi đường tại cut-off.
- Discrepancy register, root cause, owner, quyết định và trạng thái.
- Reconciliation summary, người lập, người kiểm tra và sign-off.

### 11.1. Mẫu dòng đối soát

| Snapshot | Source key | Target key | UoM | SL nguồn | SL đích | Giá trị nguồn | Giá trị đích | ΔSL | ΔGT | Kết quả |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 30/09/2026 20:00 VN | ST-01 | PL1/K01/M01/L01 | EA | 100 | 100* | 60 triệu | 60 triệu* | 0* | 0* | Khớp theo dữ kiện kỳ vọng; cần xác minh báo cáo đích thực tế |

*Các giá trị đích ở dòng mẫu là expected value để kiểm tra, không phải kết quả thực tế đã được cung cấp trong dữ liệu tình huống. Khi chạy thật, thay bằng số liệu extract từ ERP đích và chỉ kết luận PASS sau khi đối chiếu bằng chứng.*

## 12. Ví dụ thực hành: đối soát tồn kho ST-01 tại thời điểm chuyển đổi

**Dữ kiện của tình huống CD-09:**

- Công ty CT09 sử dụng VND.
- Thời gian là giờ Việt Nam.
- Chốt dữ liệu nguồn lúc **20:00 ngày 30/09/2026**.
- Đích là môi trường thử có thể đặt lại.
- Các giá trị tiền trong tình huống tính bằng triệu đồng.
- Dòng tồn kho có khóa nguồn **ST-01**, khóa đích đúng **PL1/K01/M01/L01**.
- Dữ kiện tồn: **100 chiếc × 600.000 đồng/chiếc**; giá trị được ghi là **60 triệu đồng**.

Phụ lục không định nghĩa ý nghĩa từng đoạn trong khóa ghép PL1/K01/M01/L01. Vì vậy, người làm bài phải giữ nguyên khóa và tra data dictionary/cấu hình đích để biết mỗi đoạn đại diện cho chiều nào trước khi tổng hợp theo nhà máy, kho, mặt hàng, lô hoặc vị trí.

### 12.1. Đề bài

1. Tính lại giá trị tồn từ số lượng và đơn giá được cung cấp.
2. Xác định grain tối thiểu của dòng ST-01 và các trường cần có để so sánh nguồn–đích.
3. Nêu điều kiện để xác nhận số lượng và giá trị khớp ở khóa đích.
4. Giải thích vì sao chưa thể kết luận tổng tồn của PL1, K01 hoặc các cấp cha chỉ từ một dòng dữ liệu.
5. Liệt kê bằng chứng cần thu thập trước khi ký đối soát.

### 12.2. Tự kiểm tra phép tính

\[
V=100\ \text{chiếc}\times600.000\ \text{VND/chiếc}
=60.000.000\ \text{VND}
\]

Do đó, giá trị 60 triệu VND khớp với phép nhân được nêu trong tình huống. Đây là phép kiểm tra số học trên dữ kiện đã cho; nó không tự chứng minh phương pháp định giá, physical count hoặc số liệu thực tế ở ERP đích.

### 12.3. Điều kiện để kết luận khớp

- Source extract tại đúng snapshot 20:00 ngày 30/09/2026 giờ Việt Nam có ST-01 và số lượng 100 EA.
- Mapping đã duyệt đưa ST-01 tới đúng khóa đích PL1/K01/M01/L01.
- Data dictionary xác nhận ý nghĩa các đoạn khóa và không có thành phần bị bỏ sót.
- ERP đích ghi nhận 100 EA ở đúng trạng thái sở hữu/vị trí cần đối chiếu.
- Giá trị đích là 60 triệu VND theo valuation report và cùng phạm vi định giá.
- Không có movement sau snapshot bị đưa nhầm vào hoặc bỏ sót.
- Báo cáo chi tiết và tổng hợp không đếm trùng dòng cha/con.
- Người phụ trách kho và tài chính xác nhận theo trách nhiệm.

### 12.4. Những gì chưa thể suy ra

- Không thể xác định PL1, K01, M01, L01 lần lượt là plant, warehouse, item hay lot nếu chưa có data dictionary.
- Không thể tính tổng tồn của các cấp cha nếu chưa có các dòng tồn khác trong cùng phạm vi.
- Không thể khẳng định 100 chiếc là số lượng kiểm kê vật lý; dữ kiện chỉ nêu số tồn dùng cho đối soát.
- Không thể xác nhận ERP đích đã khớp nếu chưa có target extract thực tế.
- Không thể kết luận phương pháp FIFO, bình quân hay standard cost chỉ từ phép nhân 100 × 600.000.

## 13. Kiểm thử đối soát tồn kho trước nghiệm thu

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| INV-01 | Một dòng tồn có khóa nguồn và khóa đích đúng. | Giữ nguyên source key, target key và lineage. |
| INV-02 | Số lượng nguồn/đích cùng base UoM. | So sánh đúng lượng tại cùng grain. |
| INV-03 | Nguồn và đích dùng UoM khác nhau. | Quy đổi theo hệ số approved, không làm tròn sai. |
| INV-04 | Một dòng bị gán nhầm kho/mặt hàng/lô. | Phát hiện ở cấp chi tiết dù tổng cấp cha có thể cân. |
| INV-05 | Tổng cấp cha và tổng cấp con. | Không double-count; tổng con khớp tổng cha. |
| INV-06 | Stock status khác nhau. | Không gộp unrestricted với blocked/quality nếu policy yêu cầu tách. |
| INV-07 | Hàng đi đường/chuyển kho chưa nhận. | Ghi nhận đúng phía và không nhân đôi. |
| INV-08 | Số lượng đúng nhưng giá trị sai. | Phát hiện qua valuation/subledger, cost layer và currency. |
| INV-09 | Inventory subledger so với GL. | Chênh lệch được giải thích theo tài khoản, kỳ và posting. |
| INV-10 | Movement phát sinh sau cut-off. | Không làm thay đổi snapshot chốt; được ghi nhận theo delta/ngoại lệ. |
| INV-11 | Retry/reload migration. | Không tạo tồn hoặc movement trùng. |
| INV-12 | Dòng ST-01: 100 EA × 600.000 VND. | Giá trị tính toán là 60 triệu VND; target cần được kiểm tra từ extract thực tế. |

Mỗi test phải lưu source/target data, snapshot, mapping version, expected/actual, log, người thực hiện và người xác nhận. Không đánh dấu PASS nếu chỉ tính được expected value nhưng chưa kiểm tra target thực tế.

## 14. Tiêu chí nghiệm thu và quyết định vận hành

### 14.1. Tiêu chí nghiệm thu dữ liệu

- Số lượng khớp ở mọi cấp bắt buộc và đúng base UoM.
- Giá trị khớp theo phương pháp định giá, tiền tệ và kỳ đã thống nhất.
- Không có lệch khóa, thiếu dòng hoặc trùng dòng trong phạm vi bắt buộc.
- Tổng cấp con khớp cấp cha, không cộng trùng.
- Hàng đi đường, consignment, blocked, quality và hàng thuộc bên thứ ba được phân loại đúng.
- Inventory subledger đối chiếu được với GL; mọi chênh lệch có giải thích và phê duyệt.
- Các ngoại lệ trọng yếu được xử lý hoặc có quyết định hold/exclude được duyệt.
- Có source snapshot, target extract, mapping, báo cáo chênh lệch và sign-off.

### 14.2. Quyền ký xác nhận

| Người xác nhận | Phạm vi |
|---|---|
| Trưởng kho | Số lượng, trạng thái, vị trí/lô và nghiệp vụ nhập-xuất-chuyển. |
| Kế toán kho/Finance | Giá trị tồn, phương pháp định giá, tài khoản và đối soát GL. |
| Data/migration lead | Snapshot, mapping, run log, key và kết quả nạp. |
| Trưởng vận hành | Cut-off, thời gian, khả năng phục hồi và sẵn sàng vận hành. |
| Ban chỉ đạo/cutover authority | Quyết định go/no-go, hold hoặc hoãn theo tiêu chí dự án. |

Người ký phải xác nhận đúng phần trách nhiệm của mình. Một chữ ký tổng hợp không thay thế xác nhận chuyên môn về số lượng kho hoặc giá trị kế toán.

### 14.3. Khi nào phải dừng hoặc hoãn?

Không nên mở hệ thống cho giao dịch nếu còn sai lệch chưa giải thích ở số lượng/giá trị trọng yếu, sai khóa, thiếu bằng chứng, không thể phục hồi hoặc chưa có người chịu trách nhiệm. Nếu cần hoãn, phải thực hiện theo cutover/rollback decision, bảo toàn snapshot và log, thông báo các bên và đặt kế hoạch chạy lại được kiểm soát.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ so tổng giá trị toàn công ty. | Lệch kho/mặt hàng có thể bù trừ nhau. | Drill-down tới grain bắt buộc. |
| Chỉ so số lượng, bỏ qua giá trị. | Sai valuation, giá vốn hoặc GL. | Đối soát quantity và value độc lập. |
| Gộp các stock status khác nhau. | Hàng blocked/quality bị coi như hàng sẵn dùng. | So theo trạng thái và quyền sở hữu. |
| Không chuẩn hóa UoM. | Sai số lượng hoặc hệ số quy đổi. | Quy đổi về base UoM bằng mapping approved. |
| Dùng một đơn giá nhân tổng tồn cho mọi mặt hàng. | Sai với FIFO, nhiều cost layer hoặc valuation khác nhau. | Dùng valuation report và phương pháp đã cấu hình. |
| So sánh hai snapshot khác thời điểm. | Chênh lệch giả do movement trong khoảng giữa. | Khóa cut-off hoặc xử lý delta có kiểm soát. |
| Cộng dòng tổng và dòng chi tiết. | Double-count số lượng và giá trị. | Xác định grain và quy tắc tổng hợp. |
| Chấp nhận tổng cân dù sai khóa. | Tồn của đối tượng này có thể bị gán cho đối tượng khác. | Kiểm tra source key/target key ở từng dòng. |
| Nạp lại chồng dữ liệu sau khi đã chuyển. | Tồn và movement bị nhân đôi. | Reset/rollback hợp lệ hoặc rerun idempotent theo phương án riêng. |
| Ký nghiệm thu khi chưa có target extract. | Kết luận không có bằng chứng. | Chỉ ký sau khi kiểm tra số liệu đích thực tế. |

## 16. Checklist đối soát tồn kho theo cấp

### Phạm vi và cấu trúc

- [ ] Chốt pháp nhân, nhà máy, kho, vị trí, mặt hàng, lô/serial và stock status cần quản lý.
- [ ] Xác định grain và ý nghĩa từng thành phần khóa ghép từ data dictionary.
- [ ] Chốt snapshot, timezone, cut-off và giao dịch ngoài thời điểm chốt.
- [ ] Xác nhận base UoM, hệ số, tiền tệ và phương pháp định giá.

### Số lượng và giá trị

- [ ] Đối chiếu số lượng đầu, nhập, xuất, chuyển, trả, tiêu hao và điều chỉnh.
- [ ] So quantity nguồn–đích tại từng cấp bắt buộc.
- [ ] So giá trị theo valuation report, currency, cost layer và kỳ.
- [ ] Đối chiếu inventory subledger với GL.
- [ ] Kiểm tra tổng cấp con/cấp cha và loại bỏ double-count.
- [ ] Phân biệt tồn hệ thống với kết quả kiểm kê vật lý.

### Migration và nghiệm thu

- [ ] Mapping version, source snapshot, target extract và run ID được lưu.
- [ ] Không có lệch key, thiếu/trùng dòng chưa xử lý.
- [ ] Hàng đi đường, consignment, blocked và giao dịch mở được xử lý rõ.
- [ ] Exception có owner, quyết định và bằng chứng.
- [ ] Có báo cáo chênh lệch, log, biên bản và sign-off của kho/Finance.
- [ ] Cutover authority có căn cứ go/no-go hoặc hoãn và phương án phục hồi.

**Kết quả cần đạt:** tồn kho phải khớp cả số lượng lẫn giá trị ở đúng cấp quản lý, đúng đơn vị, trạng thái, thời điểm và phạm vi định giá. Việc đối soát phải đi được từ tổng hợp xuống từng khóa chi tiết và ngược lại, đồng thời nối được sổ kho với kế toán. Chỉ khi dữ liệu đích, bằng chứng và người chịu trách nhiệm đều được xác nhận, số tồn mới đủ điều kiện để nghiệm thu và mở vận hành.
