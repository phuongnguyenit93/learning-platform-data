# Mapping đơn vị tính, tiền tệ, mã kho và trạng thái chứng từ

## 1. Vì sao bốn nhóm mapping này cần được thiết kế cẩn thận?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Khi chuyển dữ liệu giữa hai hệ thống, cùng một con số hoặc mã có thể mang ý nghĩa khác nhau do đơn vị tính, tiền tệ, cấu trúc tổ chức/kho hoặc vòng đời chứng từ không giống nhau.

Bốn nhóm mapping trong bài này có tác động trực tiếp đến số lượng, giá trị, vị trí hàng hóa và khả năng tiếp tục xử lý giao dịch:

- **Đơn vị tính (Unit of Measure – UOM):** xác định một số lượng đại diện cho bao nhiêu đơn vị cơ sở hoặc đơn vị giao dịch. Mapping sai có thể làm sai tồn kho, định mức, giá mua, giá bán và kế hoạch sản xuất.
- **Tiền tệ (Currency):** xác định đồng tiền của giao dịch, đồng tiền chức năng/kế toán và đồng tiền báo cáo; tỷ giá, ngày tỷ giá và cách làm tròn quyết định giá trị quy đổi.
- **Mã kho (Warehouse/Location):** ánh xạ địa điểm nguồn sang plant, storage location, warehouse, bin hoặc các đối tượng kho tương ứng ở ERP đích. Mapping sai có thể làm hàng hóa xuất hiện sai pháp nhân, địa điểm, trạng thái hoặc quyền quản lý.
- **Trạng thái chứng từ (Document Status):** chuyển ngữ nghĩa của vòng đời chứng từ nguồn sang trạng thái và khả năng xử lý của ERP đích. Hai mã trạng thái giống tên chưa chắc có cùng ý nghĩa; trạng thái sai có thể khiến đơn đã đóng bị xử lý tiếp hoặc đơn còn nghĩa vụ bị khóa.

Mapping không chỉ là thay một mã nguồn bằng một mã đích. Nó là tập hợp quy tắc về định nghĩa, điều kiện áp dụng, phép chuyển đổi, dữ liệu tham chiếu, ngoại lệ, thời điểm hiệu lực và người phê duyệt. Mỗi quy tắc phải có thể kiểm tra, tái lập và đối soát.

**Nguyên tắc:** Giữ nguyên ý nghĩa nghiệp vụ của dữ liệu khi chuyển hệ thống. Không ép hai giá trị thành một chỉ vì tên giống nhau, không tự suy đoán khi thiếu căn cứ và không để một bản ghi qua validation chỉ vì định dạng kỹ thuật hợp lệ.

## 2. Phân biệt chuẩn hóa, cleansing và mapping

Ba hoạt động thường diễn ra liên tiếp nhưng có mục đích khác nhau:

| Hoạt động | Mục đích | Ví dụ |
|---|---|---|
| **Chuẩn hóa (standardization)** | Đưa cách biểu diễn về một chuẩn thống nhất mà không làm đổi ý nghĩa. | Chuẩn hóa mã tiền tệ thành ISO 4217, chuẩn hóa ký hiệu đơn vị tính. |
| **Làm sạch (cleansing)** | Phát hiện và sửa lỗi, thiếu, trùng hoặc không hợp lệ dựa trên bằng chứng và quy tắc được duyệt. | Xử lý mã vật tư trùng, loại bỏ khoảng trắng, xác minh mã kho đã ngừng hoạt động. |
| **Mapping** | Ánh xạ giá trị/đối tượng nguồn sang giá trị/đối tượng đích theo quan hệ và điều kiện xác định. | Mã kho cũ WH-A/RAW ánh xạ sang plant P100, storage location RM01. |
| **Transformation** | Biến đổi giá trị theo công thức hoặc logic để phù hợp mô hình đích. | 15 thùng × 12 chiếc/thùng = 180 chiếc cơ sở. |
| **Validation** | Kiểm tra kết quả có đúng cấu trúc, quy tắc và ý nghĩa nghiệp vụ hay không. | Kiểm tra số lượng sau đổi UOM, tỷ giá đúng ngày và plant–storage location hợp lệ. |

Không nên sửa raw extract để làm cho dữ liệu trông đúng. Giữ bản nguồn bất biến, thực hiện chuẩn hóa/cleansing trên vùng làm việc có phiên bản và lưu lại giá trị trước/sau cùng lý do. Khi phát hiện sai dữ liệu nguồn, ưu tiên sửa tại source of record theo quy trình; không chỉ sửa bản sao đích rồi để lần đồng bộ sau ghi đè trở lại.

## 3. Thiết kế bộ mapping và crosswalk dùng chung

### 3.1. Crosswalk là gì?

**Crosswalk** là bảng đối chiếu có kiểm soát giữa mã/giá trị/đối tượng ở nguồn và đích. Crosswalk cần thể hiện cả trường hợp không có ánh xạ trực tiếp, ánh xạ theo điều kiện, giá trị bị ngừng sử dụng và bản ghi cần xử lý thủ công.

Một bộ mapping tối thiểu nên có các trường:

| Trường quản trị | Nội dung |
|---|---|
| Mapping ID | Mã quy tắc duy nhất. |
| Domain/object | Miền và đối tượng dữ liệu: UOM, currency, warehouse, document status... |
| Source system/object/code | Hệ thống, đối tượng và mã nguồn. |
| Target system/object/code | ERP đích, đối tượng và mã đích. |
| Condition/context | Điều kiện áp dụng như material, plant, company code, loại chứng từ hoặc ngày hiệu lực. |
| Transformation | Công thức, hệ số, quy tắc đổi mã hoặc logic suy diễn. |
| Effective from/to | Thời điểm bắt đầu/kết thúc hiệu lực. |
| Default/exception | Cách xử lý khi không tìm thấy mapping hoặc dữ liệu không hợp lệ. |
| Owner/approver | Người sở hữu nghiệp vụ, người kiểm tra và người phê duyệt. |
| Version/status | Phiên bản, trạng thái draft/approved/retired. |
| Test evidence | Bộ dữ liệu kiểm thử, kết quả và biên bản xác nhận. |

### 3.2. Các kiểu quan hệ mapping

| Kiểu quan hệ | Ý nghĩa | Ví dụ và lưu ý |
|---|---|---|
| **1:1** | Một mã nguồn tương ứng một mã đích. | Mã tiền tệ VND sang VND nếu định nghĩa và cách dùng tương đương. |
| **N:1** | Nhiều mã nguồn được gom về một mã đích. | Hai mã trạng thái cũ cùng mang ý nghĩa “đã hủy” có thể gom nếu không còn khác biệt nghiệp vụ cần lưu. |
| **1:N** | Một mã nguồn tách thành nhiều mã đích theo điều kiện. | Một kho nguồn có thể tách thành nhiều storage location theo loại tồn hoặc khu vực thực tế. |
| **Derived** | Giá trị đích được tính từ nhiều trường hoặc quy tắc. | Quy đổi số lượng theo hệ số UOM gắn với vật tư. |
| **No direct mapping** | Không có mã đích tương đương trực tiếp. | Trạng thái nguồn không còn được dùng; cần archive, chuyển ngoại lệ hoặc quyết định nghiệp vụ. |
| **Conditional mapping** | Kết quả phụ thuộc ngữ cảnh. | Cùng mã kho nguồn nhưng ánh xạ khác theo pháp nhân hoặc loại tồn. |

N:1 và 1:N không tự động là hợp lệ. Gộp nhiều mã có thể làm mất khác biệt về quyền, định giá hoặc báo cáo; tách một mã có thể cần dữ liệu bổ sung để xác định đích chính xác. Mọi quan hệ không phải 1:1 cần có lý do, owner và kiểm thử riêng.

### 3.3. Thứ tự ưu tiên khi tìm mapping

Một quy trình tra cứu mapping nên ưu tiên:

1. Quy tắc cụ thể nhất đã được phê duyệt, có đầy đủ ngữ cảnh và ngày hiệu lực.
2. Quy tắc cấp miền/đối tượng chung đã được phê duyệt.
3. Quy tắc fallback chỉ khi có căn cứ và được định nghĩa rõ.
4. Nếu không có mapping hợp lệ, đưa bản ghi vào quarantine hoặc reject theo severity.

Không dùng “mã mặc định” để tự động biến mọi giá trị không nhận diện thành một mã hợp lệ. Một kho không xác định không thể tự động chuyển sang kho chính; một trạng thái không rõ không thể tự động coi là Open.

### 3.4. Quản lý phiên bản mapping

Mỗi lần thay đổi crosswalk phải lưu phiên bản, người sửa, người duyệt, ngày hiệu lực, lý do và phạm vi ảnh hưởng. Khi chạy mock migration, phải ghi rõ mapping version nào đã được dùng. Nếu rule thay đổi sau khi ký kết quả, cần đánh giá lại bản ghi chịu ảnh hưởng và chạy lại các bước validation/reconciliation liên quan.

## 4. Mapping đơn vị tính (UOM)

### 4.1. Phân biệt đơn vị cơ sở, đơn vị giao dịch và đơn vị báo cáo

Một vật tư có thể có nhiều đơn vị:

- **Base UOM:** đơn vị cơ sở dùng để quản lý số lượng tồn hoặc tính toán nội bộ theo thiết kế ERP.
- **Purchase UOM:** đơn vị mua từ nhà cung cấp.
- **Sales UOM:** đơn vị bán cho khách hàng.
- **Production/Issue UOM:** đơn vị dùng trong sản xuất hoặc xuất dùng.
- **Alternative UOM:** đơn vị quy đổi khác được hệ thống hỗ trợ.
- **Reporting UOM:** đơn vị dùng để trình bày hoặc tổng hợp báo cáo.

Ví dụ, doanh nghiệp mua một mặt hàng theo thùng, lưu kho theo chiếc và bán theo hộp. Các đơn vị này phải được liên kết bằng hệ số chuyển đổi được xác nhận theo từng vật tư hoặc nhóm vật tư đủ đồng nhất.

Không mặc định mọi vật tư đều dùng cùng hệ số. Một thùng có thể chứa 12 chiếc ở mã vật tư A nhưng chứa 24 chiếc ở mã B. Hệ số có thể còn phụ thuộc phiên bản bao bì, nhà cung cấp, plant hoặc ngày hiệu lực.

### 4.2. Xác định chiều quy đổi và công thức

Crosswalk phải ghi rõ hệ số theo chiều nào. Nếu:

\[
1\ \text{CTN} = 12\ \text{EA}
\]

thì:

\[
\text{Số lượng EA} = \text{Số lượng CTN} \times 12
\]

và:

\[
\text{Số lượng CTN} = \frac{\text{Số lượng EA}}{12}
\]

Nếu nguồn có 15 CTN, số lượng cơ sở là 15 × 12 = **180 EA**. Không được lưu hệ số 1/12 rồi nhân theo chiều ngược hoặc áp dụng nhầm hệ số của vật tư khác.

Trong đặc tả mapping cần ghi:

- Đơn vị nguồn và đơn vị đích.
- Chiều hệ số (đơn vị đích trên một đơn vị nguồn).
- Phạm vi áp dụng: material, plant, nhà cung cấp/khách hàng nếu liên quan.
- Ngày hiệu lực và nguồn xác nhận.
- Độ chính xác, quy tắc làm tròn và xử lý phần lẻ.
- Cách kiểm tra ngược để phát hiện sai hệ số.

### 4.3. UOM dimension và khả năng chuyển đổi

Chỉ quy đổi trực tiếp giữa các đơn vị cùng đại lượng và có quan hệ được xác nhận. Ví dụ:

| Nhóm đại lượng | Ví dụ đơn vị | Điều kiện |
|---|---|---|
| Số lượng | EA, PCS, BOX, CTN | Phải biết số đơn vị chứa trong hộp/thùng và phạm vi vật tư. |
| Khối lượng | g, kg, t | Dùng hệ số theo hệ đo và độ chính xác. |
| Thể tích | mL, L, m³ | Kiểm tra nhiệt độ/điều kiện đo nếu nghiệp vụ yêu cầu. |
| Chiều dài | mm, cm, m | Xác định độ chính xác và quy tắc làm tròn. |
| Diện tích | cm², m² | Cần công thức hoặc dữ liệu kích thước phù hợp. |
| Thời gian | giây, phút, giờ | Xác định lịch làm việc nếu quy đổi thời lượng lao động. |

Không quy đổi khối lượng sang thể tích bằng một hệ số chung nếu chưa có mật độ/đặc tính vật liệu và điều kiện đo. Không dùng hệ số cố định cho hàng có quy cách thay đổi theo lô nếu doanh nghiệp cần cân thực tế.

### 4.4. UOM có quy cách biến đổi

Một số mặt hàng có trọng lượng hoặc kích thước thay đổi theo từng lô. Trong trường hợp đó:

- Dùng đơn vị bắt buộc theo nghiệp vụ và lưu giá trị đo thực tế theo batch/serial nếu ERP hỗ trợ.
- Phân biệt đơn vị đặt hàng, đơn vị tồn kho và đơn vị định giá.
- Không suy ra số lượng chính xác từ một hệ số bình quân nếu chứng từ yêu cầu số đo thực tế.
- Xác định sai số cho phép, cách cân/đo và người xác nhận.

Ví dụ, một cuộn vật liệu được mua theo cuộn nhưng xuất dùng theo mét; chiều dài thực tế từng cuộn có thể khác nhau. Mapping phải dùng chiều dài được xác nhận cho từng cuộn hoặc batch, không mặc định mọi cuộn bằng 100 mét.

### 4.5. Quy tắc làm tròn và phần lẻ

Nếu một phép chia tạo ra số lượng không thể biểu diễn theo độ chính xác của đơn vị đích, cần xác định:

- Số chữ số thập phân được phép.
- Làm tròn, làm tròn xuống hay giữ phần dư.
- Có được phép chia nhỏ bao bì/đơn vị không.
- Phần dư được quản lý ở đâu và ảnh hưởng giá trị tồn kho ra sao.
- Quy tắc có khác nhau theo vật tư hoặc quy trình không.

Không tự làm tròn số lượng lên để tránh lỗi tải nếu điều đó làm tăng tồn kho. Trường hợp không thể biểu diễn chính xác phải được owner quyết định, có rule và đối soát.

### 4.6. Kiểm tra UOM trước và sau load

- Mã đơn vị nguồn/đích tồn tại và đúng dimension.
- Hệ số đúng chiều, đúng vật tư và đúng ngày hiệu lực.
- Base UOM của vật tư không bị thay đổi ngoài ý muốn.
- Số lượng đặt, đã nhận, đã xuất và còn lại giữ nguyên ý nghĩa.
- Đơn giá theo đơn vị giao dịch được quy đổi tương ứng để tổng giá trị không đổi ngoài quy tắc.
- Báo cáo tồn kho theo UOM cơ sở và UOM thay thế có thể đối chiếu.
- Không có số lượng âm hoặc phần lẻ ngoài độ chính xác cho phép.

## 5. Mapping tiền tệ và tỷ giá

### 5.1. Phân biệt các loại tiền tệ

ERP có thể sử dụng nhiều loại tiền tệ cho các mục đích khác nhau:

- **Transaction/document currency:** đồng tiền ghi trên chứng từ với khách hàng/nhà cung cấp.
- **Functional/local/company-code currency:** đồng tiền dùng để ghi nhận kế toán theo mô hình và quy định áp dụng.
- **Group/reporting currency:** đồng tiền dùng cho báo cáo quản trị hoặc hợp nhất tập đoàn.
- **Additional currency:** loại tiền bổ sung được cấu hình để phục vụ báo cáo hoặc định giá.

Không được thay tất cả số tiền về một đồng tiền duy nhất trong quá trình migration nếu điều đó làm mất đồng tiền giao dịch hoặc khả năng tính lại tỷ giá. Với chứng từ ngoại tệ, cần giữ số tiền và currency code gốc cùng các thông tin tỷ giá/giá trị quy đổi theo cấu hình ERP.

### 5.2. Chuẩn hóa mã tiền tệ

Nên dùng danh mục tiền tệ chuẩn mà ERP đích hỗ trợ, thường dựa trên mã ISO 4217. Mapping cần kiểm tra:

- Mã nguồn có tồn tại và mang đúng ý nghĩa không.
- Mã đích có được kích hoạt trong company code và quy trình liên quan không.
- Số chữ số thập phân của tiền tệ có được nền tảng hỗ trợ đúng không.
- Tiền tệ có quy tắc hiển thị/làm tròn đặc thù không.
- Mã cũ là tiền tệ thật, đơn vị quy ước hay mã nội bộ không phải currency.

Không dựa vào ký hiệu như $, ¥ hoặc tên viết tắt không đầy đủ để xác định tiền tệ. Một ký hiệu có thể dùng cho nhiều đồng tiền; phải dựa vào mã, quốc gia, nguồn và ngữ cảnh chứng từ.

### 5.3. Xác định tỷ giá và chiều quy đổi

Mỗi quy tắc tỷ giá phải ghi rõ:

- Currency from và currency to.
- Chiều tỷ giá: bao nhiêu đơn vị tiền đích cho một đơn vị tiền nguồn.
- Loại tỷ giá: giao dịch, kế toán, cuối kỳ, bình quân hoặc loại khác theo chính sách.
- Ngày hiệu lực/ngày tỷ giá.
- Nguồn tỷ giá và người phê duyệt.
- Quy tắc nghịch đảo, làm tròn và độ chính xác.

Ví dụ minh họa:

\[
1\ \text{EUR} = 27.000\ \text{VND}
\]

Nếu hóa đơn là 1.200 EUR và tỷ giá được duyệt cho ngày ghi nhận là 27.000 VND/EUR:

\[
1.200 \times 27.000 = 32.400.000\ \text{VND}
\]

Đặc tả phải ghi rõ 27.000 là số VND cho 1 EUR. Nếu hệ thống nguồn lưu theo chiều ngược (EUR cho 1 VND), phải chuyển đổi đúng trước khi dùng; không dựa vào tên trường “rate” để suy ra chiều.

### 5.4. Chọn ngày tỷ giá

Ngày dùng để quy đổi có thể phụ thuộc loại chứng từ và chính sách kế toán:

- Ngày chứng từ.
- Ngày hạch toán.
- Ngày giao dịch hoặc ngày ghi nhận nghĩa vụ.
- Ngày cuối kỳ cho đánh giá lại số dư.
- Ngày thanh toán cho chênh lệch thanh toán.

Không tự chọn ngày hiện tại cho toàn bộ dữ liệu lịch sử. Với opening balances, cần xác định tỷ giá và phương pháp quy đổi theo ngày chốt/loại số dư; với giao dịch lịch sử, cần quyết định chuyển số tiền gốc, giá trị ghi sổ, hay cả hai theo mục đích và chính sách.

### 5.5. Số chữ số thập phân và làm tròn

Tiền tệ có quy tắc số chữ số thập phân khác nhau; ERP có thể còn có độ chính xác nội bộ riêng cho tỷ giá và số tiền. Cần phân biệt:

- Độ chính xác của tỷ giá.
- Độ chính xác tính toán trung gian.
- Số chữ số lưu trữ số tiền.
- Số chữ số hiển thị.
- Quy tắc làm tròn từng dòng hay trên tổng chứng từ.

Nếu làm tròn từng dòng khác với làm tròn tổng, có thể phát sinh chênh lệch vài đơn vị tiền. Phải chọn quy tắc theo ERP và chính sách, sau đó kiểm thử các trường hợp biên. Không sửa số tiền tổng để ép khớp mà không có bút toán/điều chỉnh được phê duyệt.

### 5.6. Kiểm tra mapping tiền tệ

- Mã tiền tệ nguồn/đích đúng và được phép dùng.
- Currency role của chứng từ được xác định.
- Tỷ giá, chiều, loại và ngày hiệu lực đúng.
- Số tiền gốc được giữ nguyên theo currency gốc.
- Giá trị quy đổi được tính lại theo rule và có thể tái lập.
- Làm tròn, decimal precision và chênh lệch được kiểm soát.
- Đối soát theo từng currency; không cộng tổng khác tiền tệ khi chưa quy đổi.

## 6. Mapping mã kho và cấu trúc địa điểm

### 6.1. Phân biệt các cấp đối tượng kho

Tên gọi khác nhau tùy ERP, nhưng cần phân biệt các khái niệm:

- **Legal entity/company code:** phạm vi pháp lý/kế toán sở hữu hoặc ghi nhận hàng tồn kho theo thiết kế.
- **Plant/site:** cơ sở vận hành, sản xuất hoặc phân phối.
- **Storage location:** khu vực quản lý tồn kho trong một plant theo mô hình ERP.
- **Warehouse:** đối tượng quản lý kho chi tiết, có thể bao gồm nhiều khu vực.
- **Storage type/area:** nhóm khu vực hoặc chức năng lưu trữ trong warehouse.
- **Bin/location:** vị trí cụ thể như dãy, kệ, ô.
- **Stock status/type:** trạng thái tồn như unrestricted, quality inspection, blocked, in-transit hoặc trạng thái tương đương.

Không coi mã kho cũ luôn tương ứng một-một với storage location. Hệ thống nguồn có thể dùng một mã kho để đại diện cho nhiều plant, nhiều khu vực vật lý hoặc nhiều loại tồn. ERP đích có thể tách chúng thành nhiều đối tượng.

### 6.2. Mapping theo ngữ cảnh

Một quy tắc mã kho nên xét:

- Source warehouse/site code.
- Pháp nhân/company code hoặc chủ sở hữu hàng.
- Plant/site đích.
- Storage location/warehouse/bin đích.
- Stock type/status.
- Material, batch/lot, serial hoặc loại hàng nếu cần.
- Ngày hiệu lực.

Ví dụ, mã WH-A ở nguồn có thể được tách:

| Điều kiện nguồn | Đối tượng đích minh họa |
|---|---|
| WH-A, loại tồn nguyên liệu, plant miền Nam | Plant P100 / Storage RM01 |
| WH-A, loại tồn thành phẩm, plant miền Nam | Plant P100 / Storage FG01 |
| WH-A, hàng chờ kiểm tra chất lượng | Plant P100 / Storage QI01 hoặc trạng thái chất lượng tương ứng |

Đây là mapping 1:N theo điều kiện. Nếu chỉ ánh xạ WH-A sang RM01, hàng thành phẩm hoặc hàng chờ kiểm tra có thể bị đưa sai vị trí và trạng thái.

### 6.3. Kiểm soát pháp nhân, sở hữu và định giá

Trước khi gộp hoặc tách mã kho, cần xác nhận:

- Hàng thuộc pháp nhân nào và có được phép di chuyển giữa các pháp nhân không.
- Plant và storage location có quan hệ hợp lệ trong ERP đích không.
- Tồn kho có được định giá theo plant, company code hoặc cấp khác theo cấu hình không.
- Hàng ký gửi, hàng của khách hàng/nhà cung cấp hoặc special stock có được phân biệt không.
- Có hàng đang vận chuyển, hàng giữ chỗ, hàng bị phong tỏa hoặc hàng chờ kiểm tra không.

Không gộp kho của hai pháp nhân chỉ vì cùng địa chỉ vật lý nếu quyền sở hữu, ghi nhận kế toán hoặc kiểm soát tồn kho khác nhau.

### 6.4. Mapping bin, batch và serial

Nếu ERP đích quản lý vị trí chi tiết hơn nguồn, cần quyết định:

- Có cần chuyển bin chính xác hay chỉ chuyển tổng theo storage location?
- Có giữ batch/lot, ngày sản xuất, hạn dùng và trạng thái chất lượng không?
- Serial number có duy nhất và được liên kết đúng với vật tư không?
- Bin đích có tồn tại, có cho phép lưu vật tư và có đủ điều kiện không?
- Nếu không có vị trí tương ứng, có khu vực staging/quarantine được duyệt không?

Không tự gán toàn bộ hàng vào một bin chung nếu điều đó làm mất khả năng truy xuất, FIFO/FEFO hoặc kiểm soát chất lượng. Nếu phải gom cấp chi tiết, cần đánh giá tác động và owner chấp thuận.

### 6.5. Kiểm tra sau mapping kho

- Mọi plant/storage location/warehouse/bin đích đều tồn tại và đang hiệu lực.
- Quan hệ company code–plant–storage location hợp lệ.
- Tổng số lượng theo material, plant, storage location và stock status khớp.
- Batch/serial, ownership, special stock và trạng thái chất lượng được giữ đúng.
- Không có tồn kho bị chuyển nhầm giữa pháp nhân hoặc loại tồn.
- Quyền người dùng tại kho đích đúng phạm vi.
- Các báo cáo tồn kho và định giá phản ánh đúng mapping.

## 7. Mapping trạng thái chứng từ và vòng đời giao dịch

### 7.1. Không ánh xạ chỉ dựa trên tên trạng thái

Trạng thái chứng từ có thể mô tả nhiều khía cạnh khác nhau:

- **Business lifecycle:** chứng từ đang soạn, đã gửi, đang xử lý, hoàn tất, đóng hoặc hủy.
- **Approval status:** chưa gửi duyệt, đang duyệt, đã duyệt, trả về hoặc từ chối.
- **Execution status:** chưa giao, giao một phần, giao đủ, nhận một phần, nhận đủ.
- **Financial status:** chưa hóa đơn, hóa đơn một phần, đã hóa đơn, thanh toán một phần/đủ.
- **Integration/technical status:** chờ gửi, đã gửi, lỗi, retry hoặc đã đồng bộ.

Một trường trạng thái đơn lẻ ở nguồn có thể không thể hiện hết các chiều này. ERP đích có thể dùng nhiều trường hoặc trạng thái tổng hợp. Mapping cần bảo toàn các nghĩa vụ còn mở và lịch sử cần thiết.

### 7.2. Xây dựng status crosswalk theo ngữ nghĩa

Ví dụ cho đơn mua:

| Trạng thái nguồn | Điều kiện thực tế | Trạng thái/biểu diễn đích gợi ý |
|---|---|---|
| DRAFT | Chưa gửi duyệt, chưa tạo nghĩa vụ. | Draft hoặc không chuyển nếu ngoài phạm vi. |
| APPROVED | Đã duyệt nhưng chưa phát hành/nhận hàng. | Approved/Open for processing theo mô hình ERP đích. |
| OPEN | Đã phát hành, chưa nhận hàng. | Open, remaining quantity bằng số lượng còn phải nhận. |
| PART_RECEIVED | Đã nhận một phần, còn số lượng mở. | Partially received/Open; giữ số đặt, số nhận và số còn lại. |
| RECEIVED | Đã nhận đủ nhưng có thể còn hóa đơn. | Fully received, chờ invoice nếu còn nghĩa vụ tài chính. |
| PART_INVOICED | Đã nhận hoặc phát hành hóa đơn một phần. | Giữ trạng thái hóa đơn một phần và số tiền/số lượng còn đối chiếu. |
| CLOSED | Không còn nghĩa vụ theo quy tắc đóng. | Closed chỉ khi các điều kiện nhận, hóa đơn và xử lý liên quan đã hoàn tất. |
| CANCELLED | Đã hủy hợp lệ, không còn nghĩa vụ thực hiện. | Cancelled/Closed với lịch sử hủy được giữ. |

Đây chỉ là ví dụ; ERP đích có thể dùng trạng thái khác. Điều cần bảo toàn là số lượng còn lại, số tiền chưa đối chiếu, phê duyệt, lịch sử và khả năng thực hiện tiếp.

### 7.3. Phân biệt đóng về vận hành với hoàn tất tài chính

Một PO có thể đã nhận đủ hàng nhưng hóa đơn chưa được ghi nhận. Nếu chỉ map trạng thái “RECEIVED” sang “CLOSED”, hệ thống đích có thể không cho xử lý hóa đơn còn thiếu. Ngược lại, một chứng từ đã hủy nhưng còn khoản phải trả hoặc phí hủy có thể vẫn cần được chuyển/đối chiếu theo quy trình tài chính.

Vì vậy, xác định trạng thái đích dựa trên các chỉ số nghiệp vụ:

- Số lượng đặt, đã giao/nhận, bị hủy và còn lại.
- Giá trị đặt, đã lập hóa đơn, đã thanh toán và còn phải đối chiếu.
- Trạng thái phê duyệt và phát hành.
- Trạng thái giao dịch liên quan hoặc chứng từ kế tiếp.
- Lý do và thời điểm đóng/hủy.

### 7.4. Trạng thái không có tương đương

Nếu nguồn có trạng thái không tồn tại ở ERP đích:

1. Làm rõ điều kiện và hành động được phép ở trạng thái nguồn.
2. Tìm trạng thái đích hoặc tổ hợp trường thể hiện cùng ý nghĩa.
3. Nếu không có tương đương, xem xét chuyển thành trạng thái trung gian, lưu ở archive hoặc đưa vào exception.
4. Xác định có cần tạo quy trình xử lý thủ công sau load không.
5. Owner và process owner phê duyệt mapping, tác động và cách xử lý giao dịch mở.

Không tự động map trạng thái không rõ thành Completed, Closed hoặc Cancelled để tránh lỗi import. Điều đó có thể làm mất nghĩa vụ và lịch sử.

### 7.5. Giữ liên kết chứng từ và lịch sử

Với giao dịch đang mở, cần bảo toàn:

- Mã chứng từ nguồn và mã đích.
- Liên kết chứng từ trước/sau, dòng chứng từ và tham chiếu.
- Số lượng/giá trị đã thực hiện và còn lại.
- Ngày, người tạo, người duyệt và quyết định cần thiết.
- Lịch sử thay đổi, hủy, trả về hoặc điều chỉnh nếu thuộc phạm vi.
- Trạng thái tích hợp để tránh gửi lại giao dịch đã xử lý.

Không nhất thiết phải tái tạo toàn bộ lịch sử phê duyệt cũ thành task có thể thao tác trong ERP mới. Có thể lưu lịch sử ở kho archive hoặc trường tham chiếu được kiểm soát, nhưng phải bảo đảm bằng chứng kiểm toán và phân biệt lịch sử với task đang mở.

## 8. Kết hợp bốn nhóm mapping trong cùng một giao dịch

Một giao dịch có thể phụ thuộc đồng thời vào UOM, tiền tệ, kho và trạng thái. Mapping từng bảng độc lập mà không kiểm tra kết hợp sẽ bỏ sót lỗi liên miền.

Ví dụ:

- Đơn mua ghi số lượng 15 CTN, trong khi ERP đích quản lý tồn theo EA.
- Đơn giá ghi 240 EUR/CTN.
- Hàng được nhận tại WH-A/RAW của hệ thống nguồn, cần ánh xạ sang plant/storage location cụ thể.
- Đơn mua đang ở trạng thái nhận một phần và còn số lượng phải nhận.
- Hóa đơn cho phần đã nhận được ghi nhận bằng EUR, trong khi sổ công ty dùng VND.

Các quy tắc phải phối hợp:

1. UOM mapping chuyển 15 CTN thành 180 EA; đơn giá 240 EUR/CTN phải tương đương 20 EUR/EA nếu giá được biểu diễn theo đơn vị cơ sở.
2. Tồn kho đã nhận 5 CTN tương ứng 60 EA; số lượng còn lại 10 CTN tương ứng 120 EA.
3. Warehouse mapping đặt 60 EA vào đúng plant/storage location và stock status; không đưa hàng chờ kiểm tra vào unrestricted stock.
4. Status mapping giữ đơn mua ở trạng thái nhận một phần, còn nghĩa vụ nhận 120 EA.
5. Hóa đơn cho 5 CTN có giá trị 1.200 EUR; nếu tỷ giá được duyệt là 27.000 VND/EUR thì giá trị quy đổi minh họa là 32.400.000 VND. Chứng từ vẫn giữ EUR là transaction currency nếu mô hình ERP yêu cầu.

Nếu chỉ map số lượng mà quên đơn giá theo UOM, tổng giá trị có thể sai. Nếu map kho mà quên stock status, hàng chờ kiểm tra có thể được dùng để xuất. Nếu map trạng thái thành Closed, 120 EA còn phải nhận có thể bị bỏ qua.

## 9. Quy trình thực hiện mapping và cleansing

~~~~mermaid
flowchart TD
    A[Chốt scope và định nghĩa nguồn/đích] --> B[Profile dữ liệu và phân loại lỗi]
    B --> C[Chuẩn hóa mã, đơn vị và định dạng]
    C --> D[Xây crosswalk và transformation rule]
    D --> E[Owner/steward xác nhận quy tắc]
    E --> F[Transform dữ liệu thử]
    F --> G[Validate từng miền và liên miền]
    G --> H{Đạt rule và đối soát?}
    H -- Không --> I[Quarantine, phân tích và sửa nguồn/rule]
    I --> F
    H -- Có --> J[Phê duyệt load-ready dataset]
    J --> K[Load và post-load validation]
    K --> L[Reconciliation và sign-off]
~~~~

### 9.1. Các bước cần thực hiện

1. **Chốt định nghĩa:** thống nhất ý nghĩa đơn vị tính, tiền tệ, mã kho, trạng thái và phạm vi áp dụng.
2. **Profiling:** thống kê mã nguồn, giá trị, quan hệ, null, duplicate và trường bất thường.
3. **Chuẩn hóa:** chuẩn hóa cách biểu diễn nhưng giữ raw value.
4. **Xây crosswalk:** lập mapping 1:1, N:1, 1:N, derived và exception.
5. **Phê duyệt:** data owner/process owner/Finance/Warehouse xác nhận theo miền.
6. **Transform:** chạy rule có version, log và khả năng tái lập.
7. **Validate:** kiểm tra cấu trúc, giá trị, quan hệ, biên và các trường hợp kết hợp.
8. **Load thử:** nạp vào môi trường thử theo đúng dependency và run ID.
9. **Post-load validation:** kiểm tra dữ liệu thực tế trong ERP đích và quy trình sử dụng.
10. **Reconcile/sign-off:** đối soát số lượng, giá trị, tồn kho, giao dịch mở và ngoại lệ.

### 9.2. Quản lý ngoại lệ

Mỗi ngoại lệ cần có:

- Dataset, bản ghi và trường bị lỗi.
- Giá trị nguồn, giá trị đích dự kiến và rule liên quan.
- Loại lỗi: thiếu mapping, sai đơn vị, tỷ giá không có, kho không hợp lệ, trạng thái không rõ...
- Severity và tác động nghiệp vụ.
- Owner/validator cần quyết định.
- Hành động, thời hạn và bằng chứng.
- Trạng thái: pending, corrected, approved exception, rejected hoặc excluded.

Không cho phép người chạy migration tự bỏ qua lỗi critical. Ngoại lệ được chấp nhận phải có người đúng thẩm quyền, lý do, phạm vi và kiểm soát bù trừ.

## 10. Kiểm thử và đối soát mapping

### 10.1. Kiểm thử theo từng nhóm

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| UOM | Hệ số đúng, hệ số thiếu, sai chiều và vật tư khác nhau. | Số lượng quy đổi đúng theo vật tư và rule. |
| UOM | Số lượng tạo phần lẻ hoặc vượt độ chính xác. | Xử lý theo quy tắc; không tự làm tròn tăng tồn. |
| Currency | Mã tiền hợp lệ/không hợp lệ, tỷ giá thiếu và sai chiều. | Reject/quarantine khi không đủ căn cứ; giữ đúng currency gốc. |
| Currency | Ngày tỷ giá khác ngày chứng từ/ngày hạch toán. | Dùng đúng rate type/date theo chính sách. |
| Warehouse | Mã kho nguồn tách theo stock type hoặc plant. | Mapping đúng điều kiện và đúng quan hệ tổ chức. |
| Warehouse | Plant/storage location không tồn tại hoặc hết hiệu lực. | Chặn hoặc quarantine, không map về kho mặc định. |
| Warehouse | Batch/serial và stock status. | Giữ đúng truy xuất và trạng thái tồn. |
| Document status | Open, partial, completed, cancelled và trạng thái không rõ. | Bảo toàn nghĩa vụ còn lại và không tạo luồng sai. |
| Document status | Đã nhận đủ nhưng chưa lập hóa đơn. | Không đóng toàn bộ nghĩa vụ tài chính nếu còn mở. |
| Cross-domain | PO có UOM, currency, warehouse và status cùng thay đổi. | Tổng giá trị, số lượng, vị trí và trạng thái nhất quán. |

### 10.2. Kiểm tra biên và tính bất biến

Với UOM, kiểm tra số lượng 0, số lượng nhỏ nhất, số lượng lớn, số lẻ và quy đổi ngược. Với tiền tệ, kiểm tra giá trị nhỏ, tỷ giá biên, tiền tệ không có decimal theo cấu hình và sai lệch do làm tròn. Với kho, kiểm tra ranh giới giữa plant, storage location, stock status và ngày hiệu lực. Với trạng thái, kiểm tra chứng từ ở thời điểm chuyển tiếp và các nghĩa vụ còn mở.

Một số tính chất cần bảo toàn:

- Quy đổi UOM thuận/nghịch không làm mất số lượng ngoài sai số được duyệt.
- Tổng giá trị dòng trước/sau transform tương đương theo currency và quy tắc làm tròn đã định.
- Tổng tồn kho theo vật tư và phạm vi không đổi khi chỉ chuyển vị trí, trừ điều chỉnh có căn cứ.
- Số lượng/giá trị còn mở của chứng từ không bị mất khi đổi status.
- Mọi bản ghi nguồn có trạng thái cuối: đã map, đã loại trừ có lý do, hoặc nằm trong exception.

### 10.3. Đối soát theo chiều dữ liệu

Không chỉ đối chiếu tổng toàn hệ thống. Cần phân tích theo:

- Vật tư, UOM, plant, storage location, batch/serial và stock status.
- Company code, currency, rate type, kỳ và tài khoản.
- Loại chứng từ, trạng thái, pháp nhân, đơn vị và số lượng còn mở.
- Mã nguồn–mã đích, số bản ghi 1:1/N:1/1:N và ngoại lệ.

Nếu tổng tồn kho toàn doanh nghiệp khớp nhưng một phần hàng bị chuyển sang sai plant, tổng vẫn cân nhưng trách nhiệm và khả năng xuất hàng sai. Đối soát phải đủ chi tiết để phát hiện lỗi phạm vi.

## 11. Ví dụ xuyên suốt: mapping một đơn mua và tồn kho liên quan

### 11.1. Dữ kiện giả định

Một doanh nghiệp chuyển dữ liệu mua hàng và tồn kho từ hệ thống cũ sang ERP mới. Một dòng PO có:

| Thuộc tính | Dữ liệu nguồn |
|---|---|
| Pháp nhân | Công ty A |
| Vật tư | MAT-001 |
| Số lượng đặt | 15 CTN |
| Đơn giá | 240 EUR/CTN |
| Số lượng đã nhận | 5 CTN |
| Số lượng còn lại | 10 CTN |
| Hóa đơn đã ghi nhận cho phần nhận | 1.200 EUR |
| Mã kho nguồn | WH-A/RAW |
| Trạng thái PO | PART_RECEIVED |
| Tỷ giá minh họa | 27.000 VND/EUR theo ngày ghi nhận đã được duyệt |

Quy tắc được owner xác nhận:

- 1 CTN = 12 EA cho MAT-001.
- ERP đích quản lý tồn kho theo EA.
- WH-A/RAW của Công ty A, loại tồn nguyên liệu đạt kiểm tra, ánh xạ sang Plant P100 / Storage RM01.
- Trạng thái PART_RECEIVED được chuyển thành trạng thái đơn mua đã nhận một phần và còn mở.
- Hóa đơn giữ transaction currency EUR; giá trị VND được ghi nhận theo rate type/date và quy tắc kế toán đã duyệt.

### 11.2. Tính toán UOM

Số lượng đặt:

\[
15\ \text{CTN}\times12=180\ \text{EA}
\]

Số lượng đã nhận:

\[
5\ \text{CTN}\times12=60\ \text{EA}
\]

Số lượng còn lại:

\[
10\ \text{CTN}\times12=120\ \text{EA}
\]

Đơn giá quy đổi:

\[
240\ \text{EUR/CTN}\div12=20\ \text{EUR/EA}
\]

Tổng giá trị PO:

\[
15\times240=3.600\ \text{EUR}
\]

Giá trị phần đã nhận theo đơn giá:

\[
5\times240=1.200\ \text{EUR}
\]

### 11.3. Mapping tiền tệ

Hóa đơn cho phần đã nhận có giá trị 1.200 EUR. Theo tỷ giá minh họa 27.000 VND/EUR:

\[
1.200\times27.000=32.400.000\ \text{VND}
\]

ERP đích phải giữ 1.200 EUR là số tiền theo chứng từ nếu transaction currency là EUR; giá trị quy đổi VND được xác định theo cấu hình và chính sách kế toán. Không thay số tiền gốc thành 32.400.000 VND rồi mất thông tin EUR.

### 11.4. Mapping kho và trạng thái

60 EA đã nhận được đưa vào Plant P100 / Storage RM01 nếu đúng loại tồn và điều kiện chất lượng. Nếu 60 EA đang ở trạng thái quality inspection, phải map sang khu vực/trạng thái kiểm tra tương ứng, không đưa thẳng vào unrestricted stock.

PO được map thành trạng thái nhận một phần, với:

- Ordered quantity: 180 EA.
- Received quantity: 60 EA.
- Remaining quantity: 120 EA.
- Invoiced amount for received quantity: 1.200 EUR.
- Remaining receipt obligation: 120 EA, còn phải theo dõi theo quy tắc đóng PO.

Không map PO thành Closed chỉ vì đã có hóa đơn 1.200 EUR hoặc đã nhận một phần. Phải bảo toàn nghĩa vụ nhận 120 EA và trạng thái hóa đơn/đối chiếu.

### 11.5. Kết quả đối soát mong đợi

| Nội dung | Nguồn sau chuẩn hóa | Đích mong đợi |
|---|---:|---:|
| Số lượng đặt | 15 CTN = 180 EA | 180 EA |
| Số lượng đã nhận | 5 CTN = 60 EA | 60 EA |
| Số lượng còn lại | 10 CTN = 120 EA | 120 EA |
| Đơn giá | 240 EUR/CTN | 20 EUR/EA nếu lưu theo base UOM |
| Giá trị PO | 3.600 EUR | 3.600 EUR |
| Hóa đơn phần đã nhận | 1.200 EUR | 1.200 EUR; quy đổi 32.400.000 VND theo rate minh họa |
| Vị trí hàng đã nhận | WH-A/RAW | P100/RM01, đúng stock status |
| Trạng thái PO | PART_RECEIVED | Partially received/Open, còn 120 EA |

Các giá trị trên là ví dụ để minh họa logic. Khi triển khai thật phải xác nhận cách ERP lưu UOM giá, giá trị dòng, thuế, tỷ giá, số dư hóa đơn và trạng thái đóng PO.

## 12. Quản trị, vai trò và phê duyệt mapping

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Phê duyệt định nghĩa, quan hệ mapping, ngưỡng và ngoại lệ của miền. |
| **Data steward** | Duy trì crosswalk, profiling, issue, phiên bản và bằng chứng. |
| **Material/Product owner** | Xác nhận UOM, hệ số, dimension và thuộc tính vật tư. |
| **Finance/Treasury** | Xác nhận currency, tỷ giá, ngày tỷ giá, độ chính xác và quy tắc ghi nhận. |
| **Warehouse/Operations owner** | Xác nhận plant, kho, bin, stock status, batch/serial và quyền sở hữu hàng. |
| **Process owner** | Xác nhận ngữ nghĩa trạng thái chứng từ và nghĩa vụ còn mở. |
| **Migration lead/ETL team** | Thực hiện mapping/transform theo phiên bản đã duyệt, lưu log và báo lỗi. |
| **QA/key user** | Kiểm thử mapping, nghiệp vụ đầu-cuối và đối soát. |
| **IT/integration owner** | Quản lý nguồn/đích, API, schema, retry và môi trường. |
| **PMO/CCB** | Quản lý phạm vi, thay đổi, lịch và quyết định vượt thẩm quyền. |

Một quy tắc mapping có thể cần nhiều người xác nhận chuyên môn, nhưng phải có một owner chịu trách nhiệm cuối cùng cho miền hoặc subdomain. Đối tác có thể đề xuất mapping và xác nhận kỹ thuật, nhưng doanh nghiệp phải phê duyệt ý nghĩa nghiệp vụ.

## 13. KPI và các sai lầm thường gặp

### 13.1. Chỉ số theo dõi

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ mapping được phê duyệt | Mapping đã duyệt / tổng mapping cần dùng. | Đo mức sẵn sàng của crosswalk. |
| Tỷ lệ bản ghi không có mapping | Bản ghi thiếu mapping hợp lệ / tổng bản ghi trong scope. | Phát hiện gap dữ liệu và rule. |
| Tỷ lệ lỗi UOM | Bản ghi có lỗi hệ số/đơn vị / tổng bản ghi kiểm tra. | Kiểm soát sai số lượng và định giá. |
| Tỷ lệ chênh lệch currency | Chênh lệch ngoài ngưỡng sau quy đổi / tổng giao dịch kiểm tra. | Kiểm soát tỷ giá và làm tròn. |
| Tỷ lệ mapping kho sai | Bản ghi sai plant/storage/status / tổng bản ghi tồn kiểm tra. | Bảo vệ tồn kho và quyền quản lý. |
| Tỷ lệ trạng thái không tương đương | Chứng từ cần xử lý ngoại lệ / tổng chứng từ mapping. | Đo độ phù hợp của status crosswalk. |
| Tỷ lệ reconciliation đạt | Control total đạt / tổng control total. | Đánh giá kết quả sau load. |
| Tỷ lệ exception quá hạn | Ngoại lệ quá SLA / tổng ngoại lệ mở. | Theo dõi trách nhiệm xử lý. |

KPI cần tách theo miền, pháp nhân, loại giao dịch và mức độ nghiêm trọng. Không dùng tỷ lệ mapping thành công tổng thể để che một lỗi critical như sai tài khoản tiền tệ hoặc chuyển tồn kho sang sai pháp nhân.

### 13.2. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng một hệ số UOM cho mọi vật tư. | Sai tồn kho, định mức và giá trị. | Mapping theo material/điều kiện, owner xác nhận và test ngược. |
| Không ghi chiều hệ số. | Nhân/chia ngược, số lượng sai nhiều lần. | Ghi rõ đơn vị đích trên một đơn vị nguồn. |
| Làm tròn số lượng để job load thành công. | Tăng/giảm tồn kho không có căn cứ. | Định nghĩa precision và xử lý phần dư. |
| Chỉ map mã tiền tệ, bỏ tỷ giá và ngày. | Giá trị quy đổi sai hoặc không tái lập. | Quản lý currency role, rate type, direction và effective date. |
| Cộng tổng nhiều tiền tệ trực tiếp. | Báo cáo tổng sai. | Đối soát theo currency trước, sau đó quy đổi theo rule. |
| Map mã kho một-một mà bỏ stock type. | Hàng chờ kiểm tra/bị chặn có thể dùng sai. | Mapping có điều kiện theo plant, loại tồn và quyền sở hữu. |
| Gộp kho hai pháp nhân vì cùng địa điểm. | Sai sở hữu, định giá và báo cáo. | Kiểm tra legal entity, valuation và intercompany rules. |
| Map status theo tên gần giống. | Mất nghĩa vụ nhận hàng/hóa đơn hoặc xử lý lại giao dịch đã đóng. | So sánh business semantics, số còn lại và trạng thái liên quan. |
| Dùng trạng thái mặc định khi không hiểu. | Chứng từ có thể bị mở/đóng sai. | Quarantine và yêu cầu process owner quyết định. |
| Thay đổi crosswalk không có version. | Không tái lập được mock migration và kết quả đối soát. | Version, effective date, approval và impact assessment. |

## 14. Checklist và bài tập áp dụng

### 14.1. Checklist trước khi ký mapping

- [ ] Định nghĩa UOM, currency, warehouse/location và document status nguồn/đích đã rõ.
- [ ] Mapping ghi đầy đủ source, target, condition, transformation và ngày hiệu lực.
- [ ] Quan hệ 1:1, N:1, 1:N, derived và no-mapping được phân loại.
- [ ] Hệ số UOM có chiều, phạm vi vật tư, độ chính xác và quy tắc phần lẻ.
- [ ] Currency role, mã tiền, rate type, rate direction, ngày và rounding được xác nhận.
- [ ] Warehouse mapping giữ đúng pháp nhân, plant, storage location, bin, stock type, batch/serial.
- [ ] Status mapping bảo toàn trạng thái phê duyệt, thực hiện, tài chính và nghĩa vụ còn mở.
- [ ] Crosswalk có owner, steward, approver, version và test evidence.
- [ ] Có positive, negative, boundary và cross-domain test.
- [ ] Đối soát theo vật tư, tiền tệ, plant/kho, trạng thái và chứng từ.
- [ ] Ngoại lệ có severity, owner, hạn và quyết định; không có lỗi critical bị bỏ qua.
- [ ] Kết quả post-load được key user/data owner xác nhận trước cutover.

### 14.2. Bài tập

Một doanh nghiệp chuyển dữ liệu của một mặt hàng từ hệ thống cũ sang ERP mới. Dữ liệu nguồn cho biết:

- Mã vật tư MAT-220.
- Đơn vị mua là BOX, đơn vị tồn kho là PCS.
- 1 BOX chứa 24 PCS theo quy cách đã được bộ phận sản phẩm xác nhận.
- Đơn mua còn mở có số lượng 8 BOX, đã nhận 3 BOX.
- Đơn giá 18 USD/BOX.
- Tỷ giá kế toán được phê duyệt cho ngày ghi nhận là 25.000 VND/USD.
- Kho nguồn WH-02 có hàng ở hai trạng thái: unrestricted và quality inspection.
- Trạng thái đơn mua nguồn là PART_RECEIVED; hệ thống còn một hóa đơn chưa đối chiếu cho phần đã nhận.

Hãy trả lời:

1. Số lượng đặt, đã nhận và còn lại theo PCS là bao nhiêu?
2. Đơn giá quy đổi theo PCS là bao nhiêu? Tổng giá trị đơn mua theo USD là bao nhiêu?
3. Nếu hóa đơn cho phần đã nhận là 54 USD, giá trị quy đổi VND theo tỷ giá giả định là bao nhiêu?
4. Mã WH-02 nên được mapping như thế nào khi có hai stock status?
5. Vì sao không thể map PART_RECEIVED thành Closed?
6. Những đối soát và ca kiểm thử nào phải đạt trước khi load chính thức?

### 14.3. Gợi ý tự đối chiếu

1. Đặt 8 × 24 = **192 PCS**; đã nhận 3 × 24 = **72 PCS**; còn lại 5 × 24 = **120 PCS**.
2. Đơn giá 18 USD/BOX ÷ 24 = **0,75 USD/PCS**; tổng giá trị đơn mua 8 × 18 = **144 USD**.
3. 54 × 25.000 = **1.350.000 VND**, với điều kiện 25.000 là số VND cho 1 USD và đúng rate type/date được duyệt.
4. Cần mapping có điều kiện theo stock status: phần unrestricted sang trạng thái unrestricted tương ứng; phần quality inspection sang khu vực/trạng thái kiểm tra chất lượng. Cả hai phải giữ đúng plant, storage location và quyền sở hữu.
5. Đơn đã nhận một phần, còn 120 PCS phải nhận; ngoài ra còn hóa đơn chưa đối chiếu. Đóng PO sẽ làm mất nghĩa vụ vận hành hoặc tài chính còn mở.
6. Đối soát số lượng theo PCS, đơn giá và tổng giá trị theo USD, giá trị quy đổi VND, tồn kho theo từng stock status/địa điểm, số lượng đã nhận/còn lại, trạng thái hóa đơn và liên kết PO–receipt–invoice. Kiểm thử hệ số UOM, tỷ giá thiếu/sai chiều, mapping kho không tồn tại, status không tương đương và trường hợp load chạy lại.

**Điểm cần ghi nhớ:** Mapping UOM phải giữ đúng số lượng và giá theo đơn vị; mapping tiền tệ phải giữ đồng tiền gốc, tỷ giá, ngày và quy tắc làm tròn; mapping kho phải bảo toàn pháp nhân, địa điểm, quyền sở hữu và trạng thái tồn; mapping trạng thái phải giữ vòng đời và nghĩa vụ còn mở của chứng từ. Khi bốn nhóm được quản lý bằng crosswalk có điều kiện, phiên bản, owner và kiểm thử liên miền, dữ liệu ERP mới có thể được nạp và vận hành mà không làm sai ý nghĩa nghiệp vụ.
