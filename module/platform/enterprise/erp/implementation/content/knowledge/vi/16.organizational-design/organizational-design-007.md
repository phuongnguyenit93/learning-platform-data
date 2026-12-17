# Đơn vị tính, quy đổi và quy tắc làm tròn

## 1. Vai trò của đơn vị tính trong triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, dữ liệu nền là một phần của thiết kế quy trình đích. Mã hàng, kho, pháp nhân, nhà cung cấp, tài khoản và **đơn vị tính (Unit of Measure – UoM)** phải được chuẩn hóa trước khi cấu hình mua hàng, tồn kho, bán hàng, sản xuất, kế toán, tích hợp và di chuyển dữ liệu. Một quy tắc UoM sai có thể làm sai số lượng đặt mua, tồn kho, định mức nguyên vật liệu, giá vốn, hóa đơn và báo cáo quản trị dù các chứng từ đều được ghi nhận thành công.

Ví dụ, doanh nghiệp mua một mặt hàng theo **thùng**, lưu kho theo **chiếc** và bán theo **lốc**. Nếu hệ thống không biết một thùng có bao nhiêu chiếc và một lốc có bao nhiêu chiếc, số lượng ở ba bộ phận sẽ không thể đối soát. Nếu hệ số đổi đúng nhưng làm tròn sai, một số lượng lẻ có thể bị biến thành số nguyên hoặc chênh lệch giá trị có thể xuất hiện giữa hóa đơn, kho và sổ cái.

Sau bài này, người học có thể:

1. Phân biệt nhóm đơn vị tính, đơn vị cơ sở, đơn vị giao dịch và quy cách đóng gói.
2. Xác định hệ số quy đổi, chiều quy đổi và phạm vi áp dụng theo mặt hàng/pháp nhân.
3. Phân biệt độ chính xác lưu trữ, độ chính xác hiển thị và bước làm tròn.
4. Thiết kế quy tắc làm tròn cho số lượng, đơn giá, tiền, thuế và tỷ giá.
5. Đánh giá ảnh hưởng tới mua hàng, kho, bán hàng, sản xuất, tích hợp, báo cáo và migration.
6. Xây dựng bằng chứng kiểm thử và đối soát để nghiệm thu dữ liệu UoM.

**Nguyên tắc cốt lõi:** mỗi đại lượng phải có đơn vị rõ ràng, mỗi hệ số phải có chiều và phạm vi, mỗi phép làm tròn phải có điểm áp dụng và quy tắc được phê duyệt. Không dùng một quy tắc làm tròn chung cho mọi loại dữ liệu.

## 2. Các khái niệm đơn vị tính cần thống nhất

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **UoM category (nhóm đơn vị)** | Nhóm các đơn vị có thể quy đổi với nhau theo cùng một đại lượng. | Nhóm khối lượng: kg, g, tấn; nhóm số lượng: chiếc, hộp, thùng. |
| **Base/stock UoM (đơn vị cơ sở)** | Đơn vị chuẩn được chọn để lưu hoặc quản lý số lượng của mặt hàng trong một phạm vi nghiệp vụ. | HH-001 quản lý tồn theo chiếc. |
| **Purchase UoM** | Đơn vị dùng trên yêu cầu/đơn mua hoặc khi nhận hàng. | Mua theo thùng 24 chiếc. |
| **Sales UoM** | Đơn vị dùng trên báo giá/đơn bán hoặc giao hàng. | Bán theo lốc 6 chiếc. |
| **Consumption/production UoM** | Đơn vị dùng cho định mức, lệnh sản xuất hoặc tiêu hao. | BOM cần 250 g nguyên liệu cho một sản phẩm. |
| **Packaging UoM / package** | Quy cách đóng gói hoặc đơn vị chứa vật lý. | Một kiện có 4 thùng; một thùng có 24 chiếc. |
| **Conversion factor (hệ số quy đổi)** | Tỷ lệ chuyển giữa đơn vị giao dịch và đơn vị cơ sở. | 1 thùng = 24 chiếc. |
| **UoM precision (độ chính xác)** | Số chữ số thập phân được phép lưu/hiển thị theo cấu hình. | Khối lượng lưu 3 chữ số thập phân. |
| **Rounding increment (bước làm tròn)** | Bội số hợp lệ gần nhất hoặc bước làm tròn được áp dụng. | Chỉ đặt hàng theo bội số 6 chiếc. |

**Nhóm đơn vị không phải là danh sách tên gọi tùy ý.** Hai đơn vị chỉ nên quy đổi nếu chúng đo cùng đại lượng và có quan hệ được xác định. Có thể đổi kg sang g; không thể tự đổi kg sang lít nếu chưa có căn cứ về khối lượng riêng hoặc hệ số riêng của mặt hàng và điều kiện đo.

### 2.1. Đơn vị cơ sở không nhất thiết là đơn vị nhỏ nhất

Doanh nghiệp chọn base UoM phù hợp với cách kiểm soát tồn kho, độ chính xác và quy trình. Một sản phẩm bán theo cuộn có thể quản lý tồn theo mét; một hóa chất có thể quản lý theo lít hoặc kg; hàng rời có thể cần đơn vị khối lượng với nhiều chữ số thập phân.

Chọn đơn vị quá lớn có thể làm mất khả năng theo dõi phần lẻ; chọn đơn vị quá nhỏ có thể khiến số lượng rất lớn và báo cáo khó đọc. Cần cân nhắc:

- Đơn vị nào được ghi nhận trong sổ kho và báo cáo tồn?
- Có phát sinh phần lẻ trong nhận, xuất, trả hoặc sản xuất không?
- Có thể đếm/đo chính xác ở đơn vị cơ sở không?
- Các hệ thống nguồn và thiết bị có hỗ trợ cùng độ chính xác không?
- Có cần theo dõi song song số lượng thương mại và số lượng thực đo không?

### 2.2. Phân biệt UoM với bao bì và đơn vị vận chuyển

**UoM** mô tả lượng của mặt hàng; **package** mô tả cách chứa/đóng gói; **handling unit** mô tả đơn vị xử lý/vận chuyển như pallet hoặc kiện được nhận diện riêng. Ví dụ, một pallet có thể chứa 40 thùng, mỗi thùng 24 chiếc; pallet là đơn vị xử lý, còn đơn vị cơ sở của mặt hàng vẫn là chiếc.

Không nên tạo UoM mới cho mọi loại pallet hoặc kiện nếu chúng chỉ là cấu trúc đóng gói. Ngược lại, nếu doanh nghiệp mua/bán theo kiện và cần tính giá, kiểm soát số lượng hoặc đối chiếu chứng từ ở đơn vị kiện, cần định nghĩa rõ cách liên kết package với UoM và mặt hàng.

## 3. Thiết kế nhóm đơn vị và hệ số quy đổi

### 3.1. Định nghĩa quan hệ theo một đơn vị cơ sở

Mỗi mặt hàng nên có một đơn vị cơ sở được phê duyệt trong phạm vi quản lý tồn kho. Các đơn vị giao dịch khác được quy đổi về đơn vị đó.

Ví dụ mặt hàng **HH-001** có:

- Đơn vị cơ sở: **chiếc (EA)**.
- Đơn vị mua: **thùng (BOX)**, với **1 BOX = 24 EA**.
- Đơn vị bán: **lốc (PACK)**, với **1 PACK = 6 EA**.
- Đơn vị xử lý: **pallet (PAL)**, trong quy cách đóng gói cụ thể có **1 PAL = 40 BOX = 960 EA**.

| Đơn vị | Quan hệ với EA | Số lượng EA tương ứng |
|---|---:|---:|
| 1 EA | 1 EA | 1 |
| 1 PACK | 6 EA | 6 |
| 1 BOX | 24 EA | 24 |
| 1 PAL (quy cách ví dụ) | 40 BOX | 960 |

Khi hệ thống lưu số lượng cơ sở:

\[
Q_{\text{base}}=Q_{\text{transaction}}\times F_{\text{to base}}
\]

Trong đó \(F_{\text{to base}}\) là số đơn vị cơ sở tương ứng với một đơn vị giao dịch. Theo ví dụ:

\[
8\ BOX\times24=192\ EA
\]

Và đổi ngược:

\[
192\ EA\div24=8\ BOX
\]

Khi cấu hình trên ERP, có sản phẩm nhập hệ số theo dạng “1 đơn vị giao dịch bằng bao nhiêu đơn vị cơ sở”, có sản phẩm lưu hệ số nghịch đảo hoặc tử số/mẫu số. Vì vậy, tài liệu thiết kế phải ghi **quan hệ bằng lời và ví dụ tính**, không chỉ ghi một con số “24” thiếu chiều.

### 3.2. Hệ số chung và quy cách riêng theo mặt hàng

Không mặc định mọi sản phẩm đều có cùng quy cách đóng gói. Một thùng nước HH-A có thể chứa 12 chai, còn thùng HH-B chứa 24 chai. Nếu dùng một UoM “thùng” với hệ số chung 12 cho cả hai sản phẩm, số lượng tồn và hóa đơn HH-B sẽ sai.

Có thể quản lý theo một trong các cách, tùy khả năng ERP:

- Hệ số quy đổi gắn với **mặt hàng và UoM**.
- Quy cách đóng gói (*packaging*) riêng theo mặt hàng.
- Định danh package/handling unit cho từng kiện thực tế.
- Bảng quy đổi có hiệu lực theo ngày, lô hoặc phiên bản quy cách nếu doanh nghiệp thực sự thay đổi đóng gói.

Nếu cùng một mặt hàng có nhiều quy cách thùng, cần ghi rõ cách nhận diện: mã bao bì, barcode, nhà cung cấp, phiên bản hoặc ngày hiệu lực. Không cho hệ thống chọn một hệ số không xác định khi nhận hàng.

### 3.3. Không quy đổi khác đại lượng nếu thiếu cơ sở

Một số trường hợp không thể dùng hệ số cố định:

- **Kg ↔ lít:** cần khối lượng riêng của đúng vật liệu và điều kiện đo; nhiệt độ hoặc thành phần có thể làm thay đổi quan hệ.
- **Cuộn ↔ mét:** chiều dài cuộn phải theo nhãn/đo thực tế; không giả định mọi cuộn đều dài như nhau nếu có nhiều quy cách.
- **Tấm ↔ m²:** diện tích phụ thuộc kích thước từng tấm; phải định nghĩa kích thước chuẩn hoặc lưu kích thước thực tế.
- **Giờ ↔ công:** cần quy ước số giờ trong một công, lịch làm việc, loại ca và cách xử lý giờ lẻ.

Với hàng có trọng lượng/chiều dài thay đổi (*catch weight/variable weight*), có thể cần lưu đồng thời đơn vị thương mại (ví dụ 1 bao) và lượng thực đo (ví dụ 24,63 kg). Hệ thống phải ghi rõ đại lượng nào quyết định số lượng, giá trị và kiểm soát tồn; không ép một hệ số cố định cho mọi bao.

## 4. Công thức quy đổi và cách kiểm tra chiều hệ số

### 4.1. Công thức cơ bản

Nếu một đơn vị giao dịch tương ứng với \(F\) đơn vị cơ sở:

\[
Q_{\text{base}}=Q_{\text{transaction}}\times F
\]

Nếu biết số lượng cơ sở và cần hiển thị đơn vị giao dịch:

\[
Q_{\text{transaction}}=\frac{Q_{\text{base}}}{F}
\]

Ví dụ 3,5 thùng × 24 chiếc/thùng = 84 chiếc. Nếu mặt hàng chỉ được mua theo thùng nguyên, 3,5 thùng có thể không hợp lệ; nhưng nếu là hàng cân/đóng gói linh hoạt, phần lẻ có thể được phép. Điều kiện nguyên hay lẻ phải nằm trong chính sách giao dịch, không tự suy ra từ phép toán.

### 4.2. Quy đổi qua nhiều cấp

Nếu một pallet có 40 thùng và mỗi thùng có 24 chiếc:

\[
1\ PAL=40\ BOX\times24\ EA/BOX=960\ EA
\]

Khi cấu hình nhiều cấp, cần kiểm tra:

- Tích hệ số có đúng với quy cách vật lý không?
- Đơn vị trung gian có thuộc cùng nhóm đại lượng?
- Có hệ số nào bị nhập ngược hoặc nhân hai lần không?
- Có cho phép nhận lẻ thùng/pallet không?
- Khi tách hoặc gộp package, hệ thống có giữ được mã lô, serial và vị trí không?

### 4.3. Kiểm tra tính nhất quán

Với hệ số cố định, đổi đi rồi đổi lại trước khi làm tròn phải trả về lượng ban đầu (trong phạm vi độ chính xác lưu trữ). Nếu:

\[
Q_{A}\xrightarrow{\times F}Q_{\text{base}}
\xrightarrow{\div F}Q_{A}
\]

mà kết quả khác đáng kể, cần kiểm tra chiều hệ số, đơn vị nguồn/đích, độ chính xác và cách hệ thống làm tròn trung gian.

Không áp dụng quy tắc đổi ngược này một cách máy móc cho đơn vị biến đổi theo lô, khối lượng riêng thay đổi hoặc phép đo thực tế. Trong các trường hợp đó, dữ liệu đo gốc phải được lưu cùng điều kiện đo và không thể khôi phục chính xác chỉ từ một hệ số trung bình.

## 5. Độ chính xác, bước làm tròn và quy tắc làm tròn

Ba khái niệm cần tách biệt:

1. **Độ chính xác lưu trữ (storage precision):** số chữ số hệ thống giữ trong dữ liệu.
2. **Độ chính xác hiển thị (display precision):** số chữ số người dùng nhìn thấy trên màn hình/báo cáo.
3. **Bước làm tròn (rounding increment):** khoảng giá trị hợp lệ hoặc bội số được phép, ví dụ mỗi lần đặt phải theo bội 6 chiếc.

Ví dụ, tồn kho có thể lưu 3 chữ số thập phân nhưng màn hình chỉ hiển thị 2. Việc hiển thị 1,24 kg không có nghĩa giá trị lưu là 1,24 kg; có thể giá trị thật được lưu là 1,236 kg. Báo cáo và phép đối soát phải dùng đúng độ chính xác được quy định, không lấy số hiển thị đã rút gọn để thay cho dữ liệu nguồn.

### 5.1. Các phương pháp làm tròn thường gặp

| Phương pháp | Ý nghĩa | Ví dụ làm tròn đến số nguyên |
|---|---|---|
| **Half up** | Phần đúng nửa trở lên làm tròn xa số 0 theo quy ước thường dùng. | 2,5 → 3; 2,4 → 2. |
| **Half even (banker's rounding)** | Trường hợp đúng nửa làm về số chẵn gần nhất. | 2,5 → 2; 3,5 → 4. |
| **Floor** | Làm tròn xuống về phía âm vô cùng. | 2,9 → 2; -2,1 → -3. |
| **Ceiling** | Làm tròn lên về phía dương vô cùng. | 2,1 → 3; -2,9 → -2. |
| **Truncate** | Cắt bỏ phần lẻ theo hướng về 0, không phải làm tròn gần nhất. | 2,9 → 2; -2,9 → -2. |

Hành vi âm/dương và tên gọi có thể khác giữa ngôn ngữ lập trình, cơ sở dữ liệu và sản phẩm ERP. Đặc tả phải ghi **phương pháp thực tế**, ví dụ biên âm/dương và phiên bản cấu hình; không chỉ ghi “làm tròn 2 số”.

### 5.2. Làm tròn số lượng theo đặc tính mặt hàng

| Loại mặt hàng/đại lượng | Ví dụ quy tắc có thể áp dụng | Điểm cần kiểm soát |
|---|---|---|
| Hàng đếm chiếc | Số lượng nguyên, bước 1 EA. | Không cho phép 2,5 chiếc nếu không có quy tắc chia nhỏ. |
| Hàng bán theo lốc | Bội số 6 EA hoặc nguyên PACK. | Nếu khách đặt 13 chiếc, phải có quy tắc tách lẻ hoặc từ chối; không tự làm thành 12/18. |
| Khối lượng | Lưu 3 chữ số thập phân, ví dụ 0,001 kg. | Độ chính xác cân, dung sai và cách xử lý phần dư. |
| Chiều dài | Lưu theo độ chính xác đo/thiết bị, ví dụ 0,01 m. | Cắt lẻ, hao hụt và đơn vị bán tối thiểu. |
| Thời gian công | Theo phút hoặc 0,1 giờ tùy chính sách. | Cách quy đổi ca, làm thêm, nghỉ và tính phí. |

Không làm tròn số lượng lên hoặc xuống chỉ để khớp quy cách nếu điều đó làm sai lượng thực nhận/xuất. Khi đơn vị giao dịch yêu cầu bội số, hệ thống nên **kiểm tra và báo lỗi/đề nghị điều chỉnh** theo quy trình thay vì âm thầm thay số.

## 6. Quy tắc làm tròn cho giá, tiền, thuế và tỷ giá

Không dùng một độ chính xác cho tất cả trường. Số lượng, đơn giá, giá trị dòng, thuế và tiền tệ có mục đích và yêu cầu khác nhau.

| Đại lượng | Cách xác định độ chính xác | Điểm cần chốt |
|---|---|---|
| Số lượng tồn | Theo đơn vị cơ sở và khả năng đo/đếm. | Số chữ số lưu, bước hợp lệ, sai số thiết bị và đơn vị lẻ. |
| Đơn giá | Đủ chính xác để nhân với lượng giao dịch và hỗ trợ quy đổi UoM. | Số chữ số lưu/hiển thị, giá theo đơn vị nào, có chuyển giá khi đổi UoM không. |
| Thành tiền dòng | Số lượng × đơn giá, trừ/ cộng điều chỉnh theo quy tắc. | Làm tròn từng dòng hay giữ độ chính xác cao đến tổng chứng từ. |
| Thuế | Theo quy tắc tính thuế và cấu hình áp dụng. | Cơ sở tính, mức thuế, thứ tự chiết khấu, làm tròn dòng hay tổng và xử lý chênh lệch. |
| Tiền tệ | Theo độ chính xác/đơn vị nhỏ nhất được cấu hình và yêu cầu áp dụng. | Tiền VND, USD hoặc ngoại tệ khác có thể có số chữ số khác; không mặc định cùng precision. |
| Tỷ giá | Đủ chữ số để quy đổi giá trị chính xác. | Nguồn tỷ giá, ngày hiệu lực, chiều tỷ giá và thời điểm làm tròn số tiền quy đổi. |
| Giá vốn/định giá tồn | Theo phương pháp định giá và độ chính xác kế toán/kho. | Tránh chênh lệch do làm tròn từng lần nhập/xuất hoặc phân bổ chi phí. |

### 6.1. Làm tròn từng dòng và làm tròn tổng chứng từ

Hai cách có thể tạo chênh lệch:

- **Line rounding:** tính và làm tròn từng dòng, sau đó cộng các dòng đã làm tròn.
- **Document rounding:** cộng các giá trị chính xác của các dòng rồi làm tròn tổng theo quy tắc chứng từ.

Ví dụ minh họa độc lập: có 3 dòng, mỗi dòng 1,5 kg × 12.345,67 VND/kg. Giả sử tiền VND trong bài được làm tròn đến 1 đồng theo **half up**, không có thuế và chiết khấu.

\[
\begin{aligned}
V_{\text{mỗi dòng}}&=1,5\times12.345,67=18.518,505\\
V_{\text{line rounding}}&=3\times18.519=55.557\\
V_{\text{document rounding}}&=\operatorname{round}(3\times18.518,505)\\
&=\operatorname{round}(55.555,515)=55.556
\end{aligned}
\]

Chênh lệch là **1 VND**. Đây không nhất thiết là lỗi nếu chính sách đã định nghĩa rõ cách tính; lỗi xảy ra khi báo giá, hóa đơn, sổ cái và báo cáo dùng các quy tắc khác nhau mà không có đối soát. Dự án phải xác nhận cách tính được yêu cầu theo chính sách kế toán và quy định áp dụng, sau đó kiểm thử cùng một kết quả xuyên hệ thống.

### 6.2. Tránh làm tròn trung gian nhiều lần

Nếu hệ thống làm tròn số lượng sau quy đổi, rồi dùng số đã làm tròn để tính tiền, rồi tiếp tục làm tròn thuế và tổng, sai số có thể tích lũy. Đặc tả nên quy định:

1. Giữ độ chính xác cần thiết trong phép quy đổi và tính toán trung gian.
2. Chỉ làm tròn tại các điểm được quy định: số lượng ghi nhận, giá trị dòng, thuế, tổng chứng từ hoặc bút toán.
3. Ghi rõ phương pháp và độ chính xác cho mỗi điểm.
4. Nếu có chênh lệch làm tròn, xác định tài khoản/điều chỉnh và quyền phê duyệt theo thiết kế tài chính.

Không tự tạo một dòng “rounding adjustment” để cân chứng từ nếu chưa có chính sách, tài khoản và quy trình được kế toán phê duyệt.

## 7. Tác động của UoM tới các phân hệ ERP

| Phân hệ/quy trình | Cách UoM được sử dụng | Rủi ro nếu cấu hình sai |
|---|---|---|
| **Mua hàng** | Yêu cầu/PO theo thùng, kiện, kg; so sánh giá và số lượng theo UoM nhà cung cấp. | Đặt sai lượng, so sánh giá sai, nhận vượt hoặc thiếu. |
| **Kho** | Lưu tồn theo base UoM, nhận/xuất/chuyển theo đơn vị giao dịch. | Tồn âm, tồn ảo, sai kiểm kê, sai lô/serial và vị trí. |
| **Bán hàng** | Báo giá/đơn bán theo lốc, hộp, kg hoặc mét; giao hàng theo đơn vị được phép. | Giao sai lượng, báo giá sai, công nợ và doanh thu sai. |
| **Sản xuất/BOM** | Định mức nguyên liệu và thành phẩm có thể dùng đơn vị khác nhau. | Tiêu hao, nhu cầu mua, hao hụt và giá thành sai. |
| **Vận tải/đóng gói** | Thùng, pallet, kiện, trọng lượng và thể tích. | Sai tải trọng, số kiện, phí vận chuyển và chứng từ giao nhận. |
| **Kế toán/định giá** | Giá trị nhập/xuất, giá vốn, phân bổ chi phí và đơn giá. | Chênh lệch tồn kho, giá vốn, công nợ và sổ cái. |
| **POS/barcode** | Barcode có thể đại diện chiếc, lốc hoặc thùng. | Quét một mã nhưng cộng sai số lượng cơ sở. |
| **Báo cáo/BI** | Tổng hợp theo đơn vị chuẩn hoặc hiển thị đơn vị quy đổi. | Cộng các đại lượng không đồng nhất hoặc so sánh sai giữa đơn vị. |
| **Tích hợp** | API/file có thể truyền số lượng, mã UoM và hệ số. | Đích hiểu nhầm đơn vị, nhân/chia hai lần hoặc mất phần lẻ. |

### 7.1. Giá mua và giá bán theo đơn vị khác nhau

Nếu mua theo thùng và lưu tồn theo chiếc, giá mua 2.400.000 VND/thùng với 24 chiếc/thùng tương đương:

\[
2.400.000\div24=100.000\text{ VND/chiếc}
\]

Nếu bán theo lốc 6 chiếc và muốn giữ cùng đơn giá cơ sở, giá tham chiếu một lốc là:

\[
100.000\times6=600.000\text{ VND/lốc}
\]

Đây là phép quy đổi giá thuần túy, chưa bao gồm chiết khấu, thuế, phí, giá bán thương mại hoặc chính sách giá theo khách hàng. ERP có thể lưu giá theo UoM cụ thể; cần kiểm tra xem hệ thống có tự quy đổi hay người dùng phải chọn bảng giá phù hợp.

### 7.2. Sản xuất và định mức

Nếu BOM dùng 250 g nguyên liệu cho một thành phẩm nhưng kho lưu kg, nhu cầu 100 thành phẩm là:

\[
100\times250g=25.000g=25kg
\]

Khi có hao hụt hoặc tỷ lệ yield, cần phân biệt **lượng tiêu chuẩn**, **lượng cấp phát thực tế**, **lượng tiêu hao** và **lượng hoàn trả**. Không cộng hao hụt vào hệ số UoM nếu đó là quy tắc công nghệ/sản xuất riêng; phải lưu và kiểm soát riêng để báo cáo có thể giải thích.

## 8. Quản trị dữ liệu UoM và thay đổi quy cách

UoM là dữ liệu nền có thể ảnh hưởng hàng nghìn giao dịch. Thay đổi hệ số không đơn giản là sửa một con số trên màn hình.

### 8.1. Ai sở hữu dữ liệu?

| Vai trò | Trách nhiệm |
|---|---|
| Chủ danh mục sản phẩm | Xác định UoM cơ sở, nhóm đơn vị và quy cách theo mặt hàng. |
| Mua hàng | Xác nhận đơn vị nhà cung cấp, giá, MOQ, bội số đặt và quy cách giao. |
| Kho/vận hành | Xác nhận cách đếm/đo, vị trí, package, lô/serial và khả năng nhận lẻ. |
| Bán hàng | Xác nhận đơn vị báo giá, bán, giao, trả và quy tắc đóng gói. |
| Sản xuất/kỹ thuật | Xác nhận đơn vị BOM, định mức, yield và đơn vị tiêu hao. |
| Tài chính/kế toán | Xác nhận giá, độ chính xác, làm tròn, định giá và đối soát. |
| IT/ERP data steward | Cấu hình, phân quyền, kiểm tra tham chiếu, phiên bản và log thay đổi. |

### 8.2. Quy trình thay đổi hệ số

1. Ghi yêu cầu thay đổi, mặt hàng, UoM, hệ số cũ/mới, lý do và ngày hiệu lực.
2. Thu thập chứng cứ quy cách: nhãn, spec, hợp đồng, xác nhận nhà cung cấp hoặc kết quả đo.
3. Phân tích tác động tới tồn hiện tại, PO/SO mở, BOM, barcode, giá, lô/serial, giao diện và báo cáo.
4. Xác định xử lý giao dịch đang mở và các chứng từ đã ghi sổ.
5. Được chủ dữ liệu, kho, mua/bán hàng và tài chính phê duyệt theo trách nhiệm.
6. Cấu hình trên môi trường thử; chạy test và đối soát.
7. Phát hành theo change/release management, áp dụng ngày hiệu lực và thông báo người dùng.
8. Theo dõi sau triển khai; giữ lịch sử hệ số cũ, mới, người sửa và phiên bản.

**Không thay hệ số hồi tố** cho giao dịch đã ghi nhận nếu chưa có quy trình điều chỉnh dữ liệu và kế toán được duyệt. Nếu quy cách thực tế thay đổi từ ngày 01/07, các giao dịch trước ngày đó phải tiếp tục được hiểu theo quy cách có hiệu lực lúc phát sinh; có thể cần phiên bản bao bì hoặc ngày hiệu lực riêng.

### 8.3. Kiểm soát thay đổi UoM

- Hạn chế quyền tạo/sửa nhóm đơn vị và hệ số.
- Chặn xóa UoM đang được tham chiếu bởi sản phẩm hoặc giao dịch.
- Cảnh báo khi thay đổi hệ số ảnh hưởng mặt hàng đã có tồn hoặc đơn mở.
- Ghi audit log, người duyệt, ngày hiệu lực và lý do.
- Kiểm tra giá mua/bán theo UoM sau thay đổi.
- Có phương án sửa sai bằng chứng từ điều chỉnh, không xóa lịch sử giao dịch.

## 9. Di chuyển dữ liệu UoM từ hệ thống cũ

Khi chuyển sang ERP mới, mã UoM trong hệ thống cũ có thể không đồng nghĩa với mã trong hệ thống đích. Ví dụ, hệ thống cũ dùng “CTN” cho thùng, nhưng một số mặt hàng có 12 chiếc/thùng và số khác 24 chiếc/thùng. Chỉ map CTN → BOX là chưa đủ; phải map cả **mặt hàng, quy cách và hệ số**.

### 9.1. Các bước migration

1. **Inventory:** lập danh sách tất cả UoM, nhóm đơn vị, sản phẩm, hệ số, bao bì, barcode và nơi sử dụng.
2. **Profiling:** tìm hệ số trống, bằng 0, âm, trùng, ngược chiều, sai nhóm hoặc khác nhau giữa các hệ thống.
3. **Mapping:** định nghĩa mã UoM nguồn–đích, base UoM, hệ số theo mặt hàng và ngày hiệu lực.
4. **Data cleansing:** chủ dữ liệu xác nhận các quy cách mâu thuẫn, không để IT tự chọn hệ số.
5. **Load thử:** nạp danh mục, kiểm tra tham chiếu sản phẩm, bảng giá, BOM, barcode và kho.
6. **Reconciliation:** đối chiếu số lượng tồn theo đơn vị cơ sở, số lượng theo package, giá trị và giao dịch đang mở.
7. **Cutover:** chốt snapshot, chuyển dữ liệu cuối, đối soát và ký xác nhận theo miền.

### 9.2. Đối soát bắt buộc

Với mỗi mặt hàng, cần so:

- Tổng lượng nguồn sau quy đổi và lượng đích theo base UoM.
- Số lượng theo từng kho, vị trí, lô và serial nếu áp dụng.
- PO/SO còn mở và lượng đã nhận/giao/hóa đơn.
- BOM và nhu cầu nguyên vật liệu nếu có sản xuất.
- Giá mua/bán sau quy đổi và tổng giá trị tồn.
- Các trường hợp phần lẻ, hàng cân đo thực tế và ngoại lệ đã phê duyệt.

Ví dụ, hệ thống cũ có 10 thùng HH-001, 1 thùng = 24 chiếc. Hệ thống đích phải thể hiện **240 chiếc**, không phải 10 chiếc hoặc 240 thùng. Báo cáo migration nên giữ cả số lượng nguồn, UoM nguồn, hệ số và lượng cơ sở đích để truy vết.

## 10. Bộ kiểm thử UoM và làm tròn

Kiểm thử cần bao gồm cả phép tính đơn lẻ và giao dịch đầu-cuối. Không chỉ xác nhận màn hình hiển thị đúng; phải kiểm tra số lượng ghi nhận, giá trị, tồn kho, chứng từ và báo cáo.

| ID | Tình huống | Kết quả cần kiểm tra |
|---|---|---|
| UOM-01 | Quy đổi 1 BOX = 24 EA. | 1 thùng thành 24 chiếc trong base UoM. |
| UOM-02 | Quy đổi ngược 192 EA sang BOX. | 8 thùng trước làm tròn. |
| UOM-03 | Một mặt hàng có 12 chiếc/thùng, mặt hàng khác 24 chiếc/thùng. | Hệ số theo mặt hàng không bị dùng lẫn. |
| UOM-04 | Nhập 2,5 EA cho mặt hàng chỉ bán nguyên chiếc. | Bị chặn hoặc xử lý theo chính sách đã duyệt; không tự làm tròn. |
| UOM-05 | Đặt 13 chiếc khi MOQ/bội số là 6. | Cảnh báo/chặn theo quy tắc; không tự đổi thành 12 hoặc 18. |
| UOM-06 | Nhận một phần PO theo thùng, còn lại giao sau. | Lượng nhận, backorder và tồn cơ sở chính xác. |
| UOM-07 | Trả hàng theo đơn vị khác đơn vị mua. | Số lượng và giá trị trả quy đổi đúng; tham chiếu giao dịch gốc. |
| UOM-08 | Giá mua theo thùng, tồn theo chiếc, bán theo lốc. | Giá quy đổi và thành tiền đúng; không nhân/chia hai lần. |
| UOM-09 | Làm tròn số lượng ở biên 0,5 theo phương pháp đã chọn. | Hành vi half up/half even hoặc phương pháp được duyệt đúng cả số âm/dương nếu có. |
| UOM-10 | Line rounding so với document rounding. | Chênh lệch được tính và xử lý nhất quán với chính sách. |
| UOM-11 | Thuế và chiết khấu trên nhiều dòng. | Cơ sở tính, thứ tự áp dụng, thuế và tổng khớp quy tắc. |
| UOM-12 | API gửi số lượng và mã UoM. | Đích hiểu đúng đơn vị; chống nhân/chia hai lần và ghi log. |
| UOM-13 | Migration mặt hàng có nhiều quy cách. | Hệ số, base UoM, tồn và barcode được đối soát. |
| UOM-14 | Thay đổi hệ số có ngày hiệu lực. | Giao dịch trước/sau ngày hiệu lực dùng đúng quy cách; lịch sử không bị ghi đè. |

Mỗi test case cần ghi phiên bản ERP, môi trường, sản phẩm, UoM, hệ số, dữ liệu đầu vào, expected result, actual result, log/ảnh, người chạy và người xác nhận. Nếu chưa chạy trên phiên bản thực tế, đánh dấu **NOT RUN** hoặc **DOC ONLY**, không gắn PASS dựa trên giả định.

## 11. Ví dụ thực hành: mua theo thùng, tồn theo chiếc, bán theo lốc

**Dữ kiện giả định:** Công ty phân phối quản lý mặt hàng HH-001 với đơn vị cơ sở EA (chiếc), purchase UoM BOX (thùng) và sales UoM PACK (lốc).

| Thông tin | Quy tắc |
|---|---:|
| 1 BOX | 24 EA |
| 1 PACK | 6 EA |
| Đơn mua | 15 BOX |
| Lần nhận đầu | 8 BOX |
| Đơn bán | 11 PACK |
| Tồn đầu kỳ | 0 EA |

### 11.1. Tính lượng nhận và lượng còn phải nhận

\[
Q_{\text{đặt}}=15\times24=360\ EA
\]

\[
Q_{\text{nhận}}=8\times24=192\ EA
\]

\[
Q_{\text{còn nhận}}=(15-8)\times24=168\ EA
\]

Sau khi xác nhận nhận hàng, tồn kho tăng **192 EA**; đơn mua còn mở **7 BOX = 168 EA**. Không được ghi nhận tồn 8 EA hoặc 8 BOX nếu sổ kho được quản lý theo EA.

### 11.2. Tính lượng xuất bán và tồn còn lại

\[
Q_{\text{bán}}=11\times6=66\ EA
\]

\[
Q_{\text{tồn sau bán}}=192-66=126\ EA
\]

Nếu cần hiển thị tồn theo PACK:

\[
126\div6=21\ PACK
\]

Kết quả là **126 EA**, tương đương **21 PACK**. PO vẫn còn 7 BOX chờ nhận; số tồn hiện có và số lượng mua còn mở là hai chỉ tiêu khác nhau.

### 11.3. Các kiểm tra bổ sung

- Nếu người dùng nhập xuất 13 EA trong khi chỉ bán nguyên PACK, hệ thống phải thực hiện chính sách chia lẻ đã duyệt hoặc báo lỗi; không tự biến thành 12/18 EA.
- Nếu barcode quét cho một thùng, hệ thống phải cộng 24 EA; nếu quét cho một lốc thì cộng 6 EA.
- Nếu nhà cung cấp thay quy cách từ 24 sang 20 EA/BOX, phải có ngày hiệu lực và phê duyệt; không sửa hồi tố đơn mua đã nhận 8 BOX theo quy cách cũ.
- Nếu trả lại 1 BOX thuộc lô đã nhận, số lượng trả phải là 24 EA và tham chiếu giao dịch nhận gốc; không mặc định trả 1 EA.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Không xác định base UoM. | Mua, kho và bán lưu số lượng không nhất quán. | Chọn đơn vị cơ sở theo chính sách tồn và quy trình. |
| Nhập hệ số mà không ghi chiều. | Hệ thống nhân thay vì chia hoặc ngược lại. | Ghi rõ quan hệ “1 BOX = 24 EA” và test hai chiều. |
| Dùng hệ số chung cho mọi sản phẩm. | Sai số lượng với mặt hàng có quy cách khác nhau. | Quản lý hệ số theo mặt hàng/bao bì và ngày hiệu lực. |
| Quy đổi kg sang lít không có căn cứ. | Sai lượng thực, giá và tồn kho. | Dùng khối lượng riêng/điều kiện đo được xác nhận hoặc không quy đổi. |
| Làm tròn số lượng để khớp bao bì. | Thiếu/thừa tồn và sai giao dịch. | Kiểm tra bội số, cho phép chia lẻ hoặc từ chối có lý do. |
| Dùng độ chính xác hiển thị thay cho lưu trữ. | Sai số tích lũy và đối soát không khớp. | Tách storage precision, display precision và rounding increment. |
| Làm tròn nhiều lần trong tính toán. | Chênh lệch tiền, thuế và giá vốn. | Giữ precision trung gian, làm tròn tại điểm được duyệt. |
| Không thống nhất line/document rounding. | Hóa đơn, báo cáo và sổ cái lệch nhau. | Chốt chính sách và kiểm thử các dòng có phần lẻ. |
| Sửa hệ số sau khi đã phát sinh giao dịch. | Lịch sử có thể bị diễn giải sai. | Quản lý ngày hiệu lực, phiên bản và chứng từ điều chỉnh. |
| Migration chỉ map tên UoM. | Hệ số theo mặt hàng và tồn không được chuyển đúng. | Map nhóm, base UoM, hệ số, bao bì và đối soát lượng. |

## 13. Checklist thiết kế và nghiệm thu UoM

Trước khi cấu hình hoặc ký nghiệm thu dữ liệu đơn vị tính, kiểm tra:

- [ ] Mỗi mặt hàng có nhóm đơn vị và đơn vị cơ sở được xác định rõ.
- [ ] Purchase, sales, production và stock UoM được phân biệt theo quy trình.
- [ ] Hệ số có chiều, nguồn xác nhận, phạm vi mặt hàng và ngày hiệu lực.
- [ ] Quy cách thùng/lốc/pallet không bị áp dụng chung sai cho sản phẩm khác.
- [ ] Các chuyển đổi khác đại lượng có căn cứ đo lường hoặc hệ số riêng được phê duyệt.
- [ ] Độ chính xác lưu trữ, hiển thị, bước làm tròn và phương pháp làm tròn được tách riêng.
- [ ] Quy tắc làm tròn cho số lượng, đơn giá, thành tiền, thuế, tỷ giá và tiền tệ được xác định.
- [ ] Đã quy định điểm làm tròn: sau quy đổi, theo dòng, theo chứng từ hay khi ghi sổ.
- [ ] Đã kiểm thử phần lẻ, bội số, nhận/xuất một phần, trả hàng, BOM và giao dịch âm nếu áp dụng.
- [ ] Giá mua/bán và giá vốn được quy đổi đúng giữa đơn vị giao dịch và đơn vị cơ sở.
- [ ] Barcode, package, lô/serial, vị trí và thiết bị cân/đo dùng đúng đơn vị.
- [ ] Migration map đúng hệ số theo mặt hàng; tồn, PO/SO mở và giá trị được đối soát.
- [ ] Thay đổi hệ số có phê duyệt, lịch sử, ngày hiệu lực và kiểm thử hồi quy.
- [ ] Chủ dữ liệu, mua hàng, kho, bán hàng, sản xuất, kế toán và IT đã xác nhận phần thuộc trách nhiệm.

**Kết quả cần đạt:** đơn vị tính và quy tắc làm tròn phải được chuẩn hóa thành dữ liệu nền có chủ sở hữu, hệ số có chiều và phạm vi, phép tính có độ chính xác rõ ràng. Khi mọi phân hệ và hệ thống tích hợp dùng cùng quy tắc đã duyệt, doanh nghiệp mới có thể đối soát số lượng, giá trị, tồn kho và chứng từ một cách nhất quán từ lúc đặt mua đến khi bán hàng, sản xuất và ghi nhận kế toán.
