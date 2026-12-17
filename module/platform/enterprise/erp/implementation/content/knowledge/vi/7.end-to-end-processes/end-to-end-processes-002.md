# Procure-to-Pay: từ nhu cầu mua đến nhận hàng, hóa đơn và thanh toán

## 1. Bức tranh tổng thể và mục tiêu học tập

**Procure-to-Pay (P2P)** là quy trình xuyên suốt từ khi đơn vị sử dụng phát sinh nhu cầu mua hàng hóa/dịch vụ, qua phê duyệt, đặt hàng, nhận hàng hoặc xác nhận dịch vụ, tiếp nhận và kiểm tra hóa đơn, ghi nhận công nợ phải trả, thực hiện thanh toán đến đối soát ngân hàng và đóng giao dịch. Quy trình kết nối **bộ phận yêu cầu mua, mua sắm, kho hoặc đơn vị nhận dịch vụ, kế toán công nợ, tài chính/ngân quỹ, bộ phận quản trị dữ liệu, kiểm soát nội bộ và nhà cung cấp**.

Trong mô-đun **ERP_IMPLEMENTATION**, việc hiểu P2P là cơ sở để khảo sát chênh lệch nghiệp vụ (fit-gap), thiết kế cấu hình ERP, tích hợp hệ thống kho/ngân hàng/hóa đơn, phân quyền, chuyển đổi và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu UAT, cutover và hỗ trợ vận hành. Một phân hệ mua hàng có thể chạy đúng riêng lẻ nhưng toàn bộ P2P vẫn thất bại khi số nhận hàng không chuyển tới công nợ, người tạo nhà cung cấp có thể tự sửa số tài khoản và duyệt thanh toán, hoặc kế toán không đối soát được các chứng từ mở.

Sau bài này, người học cần có thể:

1. Giải thích vai trò và chứng từ tại từng chặng **nhu cầu mua → yêu cầu mua → đơn mua → nhận hàng/dịch vụ → hóa đơn → công nợ → thanh toán → đối soát**.
2. Phân biệt **phê duyệt mua**, **xác nhận nhận hàng**, **chấp nhận hóa đơn** và **phê duyệt thanh toán**, cùng điều kiện để chuyển trạng thái.
3. Thiết kế các kiểm soát về ngân sách, phân quyền, đối chiếu hai/ba/bốn chiều, thanh toán trùng, quản lý nhà cung cấp và dấu vết kiểm toán.
4. Phân tích các ngoại lệ như giao hàng từng phần, hóa đơn đến trước hàng, sai lệch giá/số lượng, hàng trả lại, công nợ ngoại tệ và yêu cầu mua ngoài PO.
5. Chuyển luồng P2P thành yêu cầu triển khai, điểm tích hợp, dữ liệu chuyển đổi, kịch bản SIT/UAT và tiêu chí nghiệm thu.

## 2. Ranh giới và dòng chảy chứng từ của P2P

P2P thường bắt đầu khi một nhu cầu được ghi nhận và kết thúc khi nghĩa vụ với nhà cung cấp được thanh toán, xử lý nốt các khoản chênh lệch và đối soát sổ kế toán/ngân hàng. Tùy chính sách, có thể có mua theo hợp đồng khung, mua dịch vụ không qua kho, mua tài sản cố định, ứng trước, chi phí định kỳ hoặc mua không dùng PO theo ngoại lệ được phê duyệt. Những nhánh này cần được mô tả rõ trong phạm vi triển khai.

~~~mermaid
flowchart TD
    A["Bộ phận sử dụng: phát sinh nhu cầu"] --> B["Tạo yêu cầu mua PR"]
    B --> C{"Duyệt nhu cầu và ngân sách?"}
    C -->|Không| X["Trả lại / từ chối / điều chỉnh"]
    C -->|Có| D["Mua sắm chọn nguồn cung, phát hành PO/hợp đồng"]
    D --> E["Nhà cung cấp giao hàng hoặc thực hiện dịch vụ"]
    E --> F["Kho/đơn vị sử dụng ghi nhận GR hoặc xác nhận dịch vụ"]
    F --> G["Kế toán tiếp nhận và xác thực hóa đơn"]
    G --> H{"Đối chiếu PO – GR/SES – Invoice và kiểm soát"}
    H -->|Không đạt| I["Giữ xử lý/giữ thanh toán, giải quyết sai lệch"]
    I --> H
    H -->|Đạt| J["Ghi nhận hóa đơn và công nợ AP"]
    J --> K["Lập đề xuất thanh toán theo hạn, ưu tiên, ngân quỹ"]
    K --> L{"Phê duyệt chi và quyền ngân hàng?"}
    L -->|Không| M["Tạm dừng hoặc trả về"]
    L -->|Có| N["Gửi lệnh thanh toán"]
    N --> O["Nhận xác nhận trạng thái ngân hàng"]
    O --> P["Đối soát sao kê, xử lý trả về/chênh lệch"]
    P --> Q["Đóng nghĩa vụ và lưu dấu vết"]
~~~

**Lưu ý ranh giới:** sơ đồ thể hiện đường đi phổ biến. Tùy thiết kế ERP, hóa đơn có thể được **ghi sổ với trạng thái chặn thanh toán** trước khi đối chiếu được xử lý; hệ thống khác chỉ ghi sổ sau khi kiểm tra đạt. Cần phân biệt **invoice captured**, **invoice posted**, **invoice approved** và **invoice payable** trong quy tắc cấu hình, thay vì giả định các trạng thái này luôn trùng nhau.

### 2.1. Các chứng từ và đối tượng cốt lõi

| Đối tượng / mã thường gặp | Ý nghĩa | Đầu mối sở hữu hoặc xác nhận |
|---|---|---|
| **Purchase Requisition (PR)** – yêu cầu mua | Ghi nhu cầu, số lượng, lý do, thời điểm, đơn vị yêu cầu, ngân sách/định khoản dự kiến. | Bộ phận yêu cầu; người duyệt nhu cầu/ngân sách. |
| **Request for Quotation (RFQ) / báo giá** | Cơ sở so sánh nguồn cung và điều kiện thương mại khi quy trình mua sắm yêu cầu. | Mua sắm, hội đồng lựa chọn khi có. |
| **Purchase Order (PO)** – đơn mua | Cam kết đặt hàng với nhà cung cấp về mặt hàng/dịch vụ, giá, số lượng, lịch, điều kiện giao, pháp nhân mua và điều khoản thanh toán. | Mua sắm và người được giao quyền phát hành PO. |
| **Goods Receipt (GR)** – biên nhận hàng | Xác nhận số lượng thực nhận, kho, ngày, lô/serial, trạng thái chất lượng theo thực tế. | Kho hoặc người tiếp nhận có quyền. |
| **Service Entry Sheet (SES) / biên bản dịch vụ** | Xác nhận dịch vụ đã cung cấp, khối lượng hoàn thành, mốc nghiệm thu. | Chủ dịch vụ/chủ hợp đồng được giao xác nhận. |
| **Supplier Invoice** – hóa đơn nhà cung cấp | Yêu cầu thanh toán kèm thông tin thuế, tiền, tiền tệ, kỳ, tham chiếu PO/GR/SES. | Nhà cung cấp phát hành; kế toán công nợ tiếp nhận và kiểm tra. |
| **Credit Note / chứng từ giảm công nợ** | Điều chỉnh hợp lệ khi trả lại hàng, giảm giá hoặc hóa đơn có sai lệch cần xử lý bằng chứng từ. | Nhà cung cấp và kế toán công nợ theo quy định áp dụng. |
| **Accounts Payable (AP) open item** | Khoản công nợ còn phải thanh toán sau khi được ghi nhận. | Kế toán công nợ; tài chính chịu trách nhiệm tính đầy đủ và chính xác của số dư. |
| **Payment Proposal / Payment Run** | Danh sách khoản nợ dự kiến chi theo hạn, chiết khấu, nguồn tiền và điều kiện chặn. | AP chuẩn bị, ngân quỹ/tài chính kiểm tra và cấp có thẩm quyền duyệt. |
| **Bank Statement / Bank Reconciliation** | Bằng chứng giao dịch ngân hàng thực tế và kết quả đối chiếu với sổ ERP. | Ngân quỹ/kế toán ngân hàng; người soát xét độc lập theo chính sách. |

Một PR có thể tạo nhiều PO; một PO có nhiều dòng và nhiều lần nhận; một dòng PO có thể được thanh toán qua nhiều hóa đơn; một hóa đơn có thể tham chiếu nhiều lần nhận. Vì vậy, **quan hệ chứng từ không luôn là một–một**. Hệ thống phải giữ được tham chiếu **pháp nhân → nhà cung cấp → PO line → GR/SES → invoice line → bút toán AP → payment → sao kê**.

## 3. Từ nhu cầu mua đến yêu cầu mua được phê duyệt

### 3.1. Thu thập và chuẩn hóa nhu cầu

Bộ phận sử dụng mô tả *cần gì, số lượng bao nhiêu, mục đích, thời điểm, nơi nhận và mức ưu tiên*. Đối với hàng tồn kho, nhu cầu có thể đến từ kế hoạch bổ sung tồn, đề nghị mua thủ công hoặc lệnh sản xuất; với dịch vụ, đến từ công việc/mốc cần hoàn thành. Mã hàng, đơn vị tính, quy cách, thuế và chi phí dự kiến phải đủ rõ để tạo một yêu cầu mua khả thi.

Ví dụ, yêu cầu **“mua 100 bộ linh kiện A trong tháng 6”** cần làm rõ mỗi “bộ” gồm bao nhiêu đơn vị, có quy định về chất lượng/lô hay không, mua cho pháp nhân nào, kho nào nhận, ngân sách nào chi trả và khi nào cần dùng. Nếu không, báo giá, PO, GR và hóa đơn có thể diễn giải khác nhau.

### 3.2. Kiểm tra chính sách, nhu cầu và ngân sách

Trước khi duyệt PR, doanh nghiệp có thể kiểm:

- Nhu cầu có nằm trong danh mục/hợp đồng khung hoặc có hàng sẵn trong kho không?
- Hạn mức **ngân sách, cost center, dự án, loại chi** có phù hợp không; tài sản hay chi phí cần được phân loại đúng?
- Có yêu cầu cạnh tranh báo giá, đấu thầu hoặc phê duyệt nhà cung cấp đặc biệt không?
- Người đề xuất có tự phê duyệt được giao dịch của mình không; giới hạn ủy quyền nào áp dụng?
- Rủi ro mua khẩn cấp, mua ngoài ngân sách hoặc chia nhỏ PO để lách hạn mức được xử lý thế nào?

**PR được duyệt không tự đồng nghĩa PO đã phát hành, hàng đã nhận hay ngân sách đã được tiêu thực tế.** Tùy cấu hình, ERP có thể đặt trước ngân sách (commitment) ở bước PR hoặc PO. Khi triển khai phải xác nhận chính xác **thời điểm giữ ngân sách, giải phóng khi hủy và chuyển cam kết sang chi phí thực tế** theo chính sách tổ chức.

### 3.3. Các trường hợp cần luồng phê duyệt riêng

| Tình huống | Điều cần thiết kế |
|---|---|
| Mua thường xuyên theo danh mục chuẩn | Ngưỡng tự động, hợp đồng và giá được duyệt, quyền tạo PR/PO. |
| Mua vượt ngân sách | Kiểm tra nguồn bù, người có quyền duyệt vượt, bằng chứng phê duyệt. |
| Mua cấp bách | Điều kiện dùng cơ chế khẩn, nhật ký và rà soát hậu kiểm; không tự bỏ kiểm soát thanh toán. |
| Mua theo dự án/tài sản | Mã dự án/tài sản, người nhận, quy tắc định khoản và nghiệm thu. |
| Dịch vụ không có chứng từ kho | Cơ chế SES/biên bản hoàn thành thay cho GR vật tư. |
| Giao dịch liên pháp nhân | Pháp nhân ký hợp đồng, bên nhận lợi ích, định khoản, thanh toán và quyền truy cập phải nhất quán. |

## 4. Từ yêu cầu mua sang chọn nguồn cung và đơn mua

### 4.1. Chọn nhà cung cấp và kiểm soát danh mục

Mua sắm kiểm tra nhà cung cấp đã được phê duyệt, báo giá/hợp đồng và điều kiện giao dịch. **Supplier Master** cần có mã định danh nhất quán, tên pháp lý, mã số thuế khi áp dụng, địa chỉ, thông tin liên hệ, điều khoản thanh toán, tài khoản ngân hàng và trạng thái sử dụng theo pháp nhân.

**Thông tin tài khoản nhận tiền là dữ liệu nhạy cảm về rủi ro gian lận.** Quy trình tạo hoặc sửa tài khoản phải có xác minh độc lập phù hợp (chẳng hạn kênh liên hệ đã được xác thực từ trước), phân tách người nhập với người duyệt và lưu lịch sử trước/sau. Không coi email đổi tài khoản từ địa chỉ trông giống nhà cung cấp là bằng chứng đủ để sửa dữ liệu và chuyển tiền.

Nên áp dụng kiểm tra trùng nhà cung cấp bằng **mã số thuế/định danh, tên, địa chỉ, ngân hàng** theo chính sách và đặc thù địa phương. Dữ liệu được chuẩn hóa nhưng không tự gộp hai pháp nhân khác nhau chỉ vì tên gần giống.

### 4.2. PO là baseline của việc nhận và đối chiếu hóa đơn

Một đơn mua cần đủ thông tin:

| Nhóm | Nội dung |
|---|---|
| Đối tác giao dịch | Pháp nhân mua, nhà cung cấp được phê duyệt, người liên hệ và điều khoản hợp đồng. |
| Dòng PO | Mã hàng/dịch vụ, mô tả, đơn vị tính, số lượng, giá đơn vị, tiền tệ, mức thuế phù hợp. |
| Thực hiện | Kho/địa điểm hoặc người nhận dịch vụ, ngày dự kiến, lô giao, yêu cầu chất lượng. |
| Kế toán và kiểm soát | Cost center/tài khoản/dự án, ngân sách hoặc commitment, dung sai nhận hàng/hóa đơn, phân quyền. |
| Thanh toán | Điều khoản trả tiền, mốc nghiệm thu hoặc điều kiện tạm ứng, chiết khấu hợp lệ. |
| Dấu vết | PR/hợp đồng/báo giá tham chiếu, phiên bản sửa đổi, lịch sử phê duyệt và trạng thái PO. |

Đầu ra cần phân biệt **PO đã tạo**, **PO đã duyệt**, **PO đã gửi/nhà cung cấp xác nhận**, **PO đã nhận từng phần**, **PO đã nhận đủ**, **PO đóng/hủy**. Khi đổi giá, số lượng hoặc điều kiện thương mại sau khi duyệt, yêu cầu kiểm soát sửa PO và đánh giá tác động lên hàng đã nhận/hóa đơn đã ghi sổ; không được âm thầm sửa lịch sử làm mất dấu vết.

### 4.3. Ràng buộc số lượng

Với một dòng PO:

**Số lượng chưa nhận theo PO = Số lượng đặt còn hiệu lực − Số lượng nhận ròng** (đã xét trả hàng/đảo nhận và quy tắc đóng dòng).

Tuy nhiên, lượng **đã hóa đơn**, lượng **đã nhận**, lượng **đã thanh toán** là ba chiều riêng biệt. Một PO đã nhận đủ không chứng minh đã có đủ hóa đơn; một hóa đơn đã thanh toán không chứng minh mọi khoản mua đều đã nhận đúng nếu các kiểm soát bị bỏ qua.

## 5. Nhận hàng hoặc xác nhận hoàn thành dịch vụ

### 5.1. Goods Receipt (GR) phản ánh sự kiện nhận thực tế

Người tiếp nhận kiểm số lượng, đơn vị tính, tình trạng, lô/serial/hạn dùng khi cần, kho và tham chiếu PO/dòng PO. Nếu giao **60/100** đơn vị, chỉ ghi GR 60; phần còn lại theo dõi là chưa nhận. Tránh ghi đủ 100 để “hợp hóa đơn” khi thực tế chỉ có 60.

Tùy chính sách chất lượng, hàng nhận có thể ở trạng thái **quarantine/chờ kiểm tra**, **được chấp nhận**, **bị từ chối** hoặc **trả lại**. Cần phân biệt nhận vật lý và chấp thuận chất lượng, nhất là khi chỉ hàng đạt chất lượng mới được đưa vào tồn khả dụng hoặc đối chiếu cho thanh toán.

### 5.2. Nhận dịch vụ khác nhận hàng

Đối với tư vấn, bảo trì hoặc dịch vụ theo mốc, không có GR vật lý tương tự kho hàng. **Service Entry Sheet (SES)** hoặc biên bản xác nhận khối lượng dịch vụ cần có người được giao quyền xác nhận **dịch vụ đã hoàn thành** theo hợp đồng, thời gian, đơn giá hoặc milestone. Chỉ có hóa đơn và hợp đồng chưa đủ chứng minh dịch vụ đã được cung cấp.

Ví dụ hợp đồng dịch vụ có mốc hoàn thành **80%**, đơn vị sử dụng chỉ xác nhận **60%** đạt chất lượng; không tự ghi nhận 80% để nhà cung cấp được thanh toán toàn bộ phần chưa nghiệm thu. Nếu hợp đồng quy định tạm ứng theo mốc, phải thể hiện nhánh xử lý và chứng từ kiểm soát riêng.

### 5.3. Ngoại lệ nhận hàng

| Tình huống | Dữ liệu cần ghi | Hành động kiểm soát |
|---|---|---|
| Nhận từng phần | PO line, GR từng lần, số còn thiếu, ngày hẹn. | Không vượt lượng thực nhận; theo dõi phần chưa hoàn tất. |
| Nhận dư | Số lượng thực tế, dung sai, lý do và người cho phép. | Giữ phần vượt nếu ngoài dung sai; chấp thuận hoặc hoàn trả theo quy trình. |
| Hàng lỗi/đổi trả | Mã lô/serial, biên bản chất lượng, GR return/reversal. | Cập nhật tồn kho, GR/IR và công nợ tương ứng; yêu cầu credit note khi cần. |
| Nhà cung cấp giao sai đơn vị tính | Đơn vị PO, đơn vị thực nhận, hệ số quy đổi. | Xác minh quy đổi và dữ liệu giá trước khi ghi nhận; tránh đếm hai lần. |
| Nhận trước PO | Nguyên nhân, chứng cứ giao dịch và ủy quyền đặc biệt. | Xử lý qua luồng ngoại lệ đã duyệt; không tạo PO hồi tố để che dấu sai phạm. |
| Hàng đã nhận chưa có hóa đơn | GR, giá trị tạm tính, số ngày tồn. | Theo dõi tài khoản chờ hóa đơn/GR-IR và dự phòng kế toán theo chính sách. |

## 6. Tiếp nhận hóa đơn và đối chiếu trước thanh toán

### 6.1. Trước đối chiếu, phải xác thực hóa đơn

AP nhận hóa đơn qua kênh được phép, kiểm nhà cung cấp/pháp nhân mua, mã số hóa đơn, ngày, đồng tiền, điều khoản trả tiền, số thuế, chứng từ tham chiếu và định dạng yêu cầu theo quy định áp dụng. Hệ thống có thể dùng OCR hoặc tích hợp hóa đơn điện tử, nhưng kết quả trích xuất cần cơ chế kiểm tra dữ liệu bất thường.

**Kiểm tra trùng** không chỉ so số hóa đơn đơn lẻ: có thể kết hợp nhà cung cấp, pháp nhân, số hóa đơn được chuẩn hóa, ngày, tiền tệ, tổng tiền và trường hợp số hóa đơn bị nhập khác định dạng. Cần định nghĩa cách xử lý hóa đơn điều chỉnh, thay thế và các ngoại lệ hợp pháp để tránh chặn nhầm.

### 6.2. Phân biệt đối chiếu hai, ba và bốn chiều

| Cơ chế | Đối tượng so sánh | Áp dụng điển hình | Điều có thể bị bỏ sót |
|---|---|---|---|
| **2-way matching** | **PO ↔ hóa đơn** | Một số loại chi phí không cần GR/SES theo chính sách. | Chưa có xác nhận giao hàng hoặc dịch vụ thực tế; cần kiểm soát bù đắp. |
| **3-way matching** | **PO ↔ GR/SES ↔ hóa đơn** | Mua hàng kho hoặc dịch vụ cần chấp nhận khối lượng. | Chưa chắc hàng đạt chất lượng nếu GR chỉ ghi nhận vật lý. |
| **4-way matching** | **PO ↔ GR ↔ xác nhận kiểm tra chất lượng ↔ hóa đơn** | Hàng thuộc quy trình kiểm soát chất lượng trước thanh toán. | Phải xác định chính xác điều kiện hàng được chấp nhận và quyền xác nhận chất lượng. |

Các đối tượng thường phải đối chiếu gồm **đúng nhà cung cấp/pháp nhân, mã hàng/dịch vụ, đơn vị tính, số lượng, giá, tiền tệ, điều kiện thuế, chiết khấu và dòng tham chiếu**. Dung sai được cấu hình theo chính sách; không có ngưỡng phần trăm chung bắt buộc với mọi ERP.

### 6.3. Số lượng nhận ròng và số đã hóa đơn

Đối với một dòng PO dùng 3-way matching:

**Số lượng nhận còn khả dụng để đối chiếu hóa đơn = Số lượng GR/SES ròng đủ điều kiện − Số lượng đã được đối chiếu với các hóa đơn hợp lệ chưa bị hủy/đảo.**

Ví dụ PO đặt 100 đơn vị, mới nhận 60, chưa có hóa đơn nào khác. Nhà cung cấp gửi hóa đơn 65 đơn vị: **5 đơn vị chưa có bằng chứng nhận**. Trừ khi có quy tắc ngoại lệ hợp lệ, phải giữ phần sai lệch và yêu cầu xử lý; không nên dùng toàn bộ số lượng PO 100 để kết luận hóa đơn 65 là phù hợp.

Đối chiếu giá cần tính đến **đơn vị giá, hệ số quy đổi, chiết khấu, phụ phí và điều kiện thuế**; ví dụ PO ghi giá theo hộp 10 đơn vị nhưng hóa đơn ghi giá theo từng đơn vị thì phải quy đổi trước khi so sánh.

### 6.4. Quy tắc định tuyến sai lệch

~~~mermaid
flowchart TD
    A["Nhận hóa đơn"] --> B{"Nhà cung cấp, pháp nhân, số hóa đơn hợp lệ và không trùng?"}
    B -->|Không| R["Giữ hóa đơn; AP xác minh / trả nhà cung cấp"]
    B -->|Có| C{"Có PO hoặc ngoại lệ non-PO hợp lệ?"}
    C -->|Không| S["Luồng non-PO theo thẩm quyền; không tự hợp thức hóa"]
    C -->|Có| D{"Loại mua có cần GR/SES/kiểm tra chất lượng?"}
    D -->|Có| E["Kiểm chứng GR/SES/QC theo chính sách"]
    D -->|Không| F["Đối chiếu PO – hóa đơn và kiểm soát bù đắp"]
    E --> G{"Số lượng, giá, thuế và dung sai đạt?"}
    F --> G
    G -->|Không| H["Chặn/phân luồng ngoại lệ theo nguyên nhân"]
    H --> I["Sửa PO có phê duyệt / GR / hóa đơn / credit note nếu phù hợp"]
    I --> G
    G -->|Có| J["Ghi nhận/giải phóng hóa đơn theo cấu hình ERP"]
    J --> K["Công nợ AP đủ điều kiện lập đề xuất thanh toán"]
~~~

**Không được thay đổi PO hồi tố, ghi nhận GR khống, thay ngưỡng dung sai hoặc hạ quyền kiểm soát chỉ để một hóa đơn vượt qua kiểm tra.** Nếu chấp nhận ngoại lệ theo chính sách, phải có đúng cấp phê duyệt, lý do, giá trị tác động và lịch sử kiểm toán.

## 7. Kế toán công nợ, GR/IR và chốt sổ

### 7.1. Phân biệt ba thời điểm kinh tế

**Đơn đặt hàng:** có thể tạo cam kết ngân sách nhưng thông thường chưa ghi nhận nợ phải trả cuối cùng chỉ vì PO được phát hành. **Nhận hàng/dịch vụ:** có thể tạo hàng tồn kho/chi phí và khoản chờ hóa đơn tùy chính sách kế toán. **Hóa đơn hợp lệ được ghi sổ:** tạo hoặc điều chỉnh khoản phải trả nhà cung cấp và thuế đầu vào theo điều kiện áp dụng. **Thanh toán:** giảm khoản phải trả và ghi nhận tiền đi, sau đó được đối chiếu với ngân hàng.

Để tránh nhầm, nhiều hệ thống dùng tài khoản trung gian **GR/IR (goods received/invoice received)** hoặc cơ chế tương đương nhằm đối chiếu giá trị đã nhận với giá trị đã xuất hóa đơn. Chi tiết bút toán có thể thay đổi theo hệ thống, chuẩn kế toán, quyền sở hữu hàng, loại mua và chính sách của doanh nghiệp.

### 7.2. Ví dụ hạch toán giản lược

**Giả định chỉ để minh họa:** doanh nghiệp mua hàng tồn kho, giá tính theo đơn vị **200.000 VND chưa thuế**, số lượng đã nhận **60**, thuế giá trị gia tăng giả định **10%** được khấu trừ đầy đủ, chưa xét phí vận chuyển/chiết khấu. Thuế suất thực tế và khả năng khấu trừ phải được xác định theo giao dịch và quy định áp dụng.

| Sự kiện | Nợ | Có | Số tiền |
|---|---|---|---:|
| Nhận 60 đơn vị theo PO | Hàng tồn kho | GR/IR | 12.000.000 VND |
| Ghi sổ hóa đơn hợp lệ 60 đơn vị | GR/IR | Công nợ phải trả AP | 12.000.000 VND |
| Ghi nhận thuế đầu vào hợp lệ của hóa đơn | Thuế GTGT đầu vào được khấu trừ | Công nợ phải trả AP | 1.200.000 VND |
| Thanh toán hóa đơn | Công nợ phải trả AP | Tiền gửi ngân hàng | 13.200.000 VND |

Hai dòng tại bước hóa đơn thể hiện **tổng Có AP = 13.200.000 VND**, tương ứng **12.000.000 + 1.200.000**. Trong nghiệp vụ thực, việc ghi nhận và phân bổ thuế cần đúng chứng từ và chính sách; ví dụ này không mô tả tất cả trường hợp kế toán.

Khi số tiền GR khác hóa đơn, có thể phát sinh **chênh lệch giá, chênh lệch tỷ giá, hàng trả lại, khoản chờ hóa đơn hoặc khoản chưa đối chiếu**. Tài chính phải xác định cách hạch toán/đối soát theo nguyên tắc đã duyệt. Không để tồn GR/IR lâu ngày mà không có chủ xử lý.

### 7.3. Báo cáo phục vụ kiểm soát công nợ

Các danh sách hữu ích:

- **Open PO:** đơn mua/dòng PO còn số lượng hoặc giá trị chưa nhận/chưa đóng.
- **GR/IR aging:** nhận hàng chưa có hóa đơn, hóa đơn chưa khớp GR, giá trị và số ngày tồn.
- **AP open items:** hóa đơn còn phải trả theo nhà cung cấp, pháp nhân, đồng tiền và ngày đến hạn.
- **Invoice blocks:** các hóa đơn bị giữ vì thiếu GR, sai giá, trùng, thiếu phê duyệt hoặc rủi ro dữ liệu.
- **Debit/Credit adjustments:** các khoản giảm/tăng công nợ cần chứng từ và đối soát.
- **AP aging and overdue:** công nợ theo tuổi nợ, nợ quá hạn, hóa đơn đang tranh chấp và khoản đã lên lệnh thanh toán chưa được ngân hàng xác nhận.

**Bảng chi tiết phải truy được đến chứng từ gốc và trạng thái thực tế**, thay vì chỉ báo tổng tiền; việc khóa kỳ cần kế hoạch xử lý chứng từ đến muộn, accrual và đối soát phần mở.

## 8. Phê duyệt và thực hiện thanh toán

### 8.1. Từ khoản phải trả sang đề xuất chi

Thanh toán thường được lập theo **ngày đến hạn, điều kiện chiết khấu, ưu tiên ngân quỹ, mức độ tranh chấp, trạng thái chặn, hạn mức và đồng tiền**. AP có thể tạo **payment proposal**, nhưng tài chính/ngân quỹ cần rà soát độc lập các khoản được chọn.

Một đợt chi hợp lệ phải kiểm:

1. Hóa đơn thuộc đúng pháp nhân và nhà cung cấp, đã được ghi nhận và **đủ điều kiện thanh toán**.
2. Số tiền chưa thanh toán, khoản đã ứng trước/đã trả một phần và credit note đã được áp dụng đúng.
3. Tài khoản ngân hàng nhận tiền là bản đã xác minh và phê duyệt; thay đổi sát ngày chi được kiểm tra riêng.
4. Người lập, người duyệt danh sách, người phát lệnh và người duyệt tại ngân hàng có thẩm quyền phù hợp, phân nhiệm theo chính sách.
5. Lịch trả tiền và thanh khoản đáp ứng phê duyệt ngân quỹ; không tự thanh toán sớm khi cần quản lý vốn lưu động.
6. Thanh toán nhiều tiền tệ hoặc xuyên pháp nhân có hồ sơ và quy tắc riêng, bao gồm phí và tỷ giá theo thực tế.

### 8.2. Trạng thái thanh toán phải rõ

Không nên coi **“đã tạo payment file”** hoặc **“ngân hàng đã nhận file”** là **“nhà cung cấp đã được trả tiền”**. Các trạng thái có thể gồm: **đã đề xuất → đã duyệt → đã gửi ngân hàng → ngân hàng chấp nhận xử lý → hoàn tất/quyết toán → đã đối soát**, cùng nhánh **từ chối/trả lại/huỷ**.

Tích hợp ngân hàng cần chỉ rõ ý nghĩa từng mã phản hồi. Nếu phát lệnh qua API nhưng timeout, không tự phát lại lệnh thanh toán mà chưa xác minh trạng thái hoặc cơ chế chống trùng; nếu không có thể chuyển tiền hai lần.

### 8.3. Đối soát và đóng giao dịch

Ngân quỹ/kế toán ngân hàng đối chiếu lệnh chi ERP với dòng tiền thực tế trên sao kê, số tiền, ngày, mã giao dịch, phí và tiền tệ. Khoản ngân hàng từ chối, khoản trả lại hoặc lệch số tiền cần được xử lý thành **ngoại lệ có chủ sở hữu**, không tự đánh dấu “Paid” để đóng báo cáo.

Đối với thanh toán một phần, hóa đơn giữ **số dư AP còn mở** hoặc cơ chế residual/open item tương đương. Nếu điều khoản có chiết khấu thanh toán hợp lệ, việc ghi nhận khoản giảm phải theo quy tắc kế toán và thuế áp dụng, không đơn giản trừ số tiền trên hóa đơn gốc mà thiếu dấu vết.

## 9. Các ngoại lệ P2P thường gặp và hướng xử lý

| Ngoại lệ | Vì sao rủi ro | Cách xử lý cần kiểm chứng |
|---|---|---|
| **Hóa đơn đến trước nhận hàng** | Chưa có bằng chứng khối lượng đã giao. | Capture/giữ theo chính sách, chờ GR/SES hoặc áp dụng nhánh ngoại lệ được duyệt; không tự tạo GR. |
| **Giao hàng từng phần** | Một PO có nhiều GR/hóa đơn, dễ thanh toán vượt nhận. | Theo dõi số lượng nhận ròng và hóa đơn đã ghép theo từng dòng/lần nhận. |
| **Giá hóa đơn khác PO** | Chi sai hoặc sai giá vốn/chi phí. | Áp ngưỡng giá có thẩm quyền; yêu cầu điều chỉnh, giải trình hoặc sửa PO có duyệt trước khi giải phóng. |
| **Hàng không đạt chất lượng** | Đã có GR nhưng không nên trả tiền phần chưa chấp nhận. | Quản lý quality hold, return/reversal, credit note và số dư phù hợp. |
| **Hóa đơn trùng hoặc nhập lại** | Trả tiền nhiều lần cho cùng nghĩa vụ. | Kiểm tra trùng ở capture và payment run; lưu khóa/định danh chứng từ. |
| **Mua không có PO (non-PO)** | Bỏ qua chọn nguồn cung hoặc duyệt ngân sách. | Chỉ dùng với loại chi được chính sách cho phép; có người xác nhận lợi ích, kiểm ngân sách và hóa đơn. |
| **Nhà cung cấp đổi tài khoản ngân hàng** | Nguy cơ giả mạo và chuyển sai người nhận. | Xác minh độc lập, maker-checker, log thay đổi và cảnh báo tại thời điểm chi. |
| **Hóa đơn nhiều PO/đơn vị** | Sai định khoản hoặc gộp không đúng pháp nhân. | Phân bổ theo tham chiếu hợp lệ, kiểm thuế và trách nhiệm từng pháp nhân. |
| **Ứng trước hoặc đặt cọc** | Dễ ghi trùng nợ/chi khi hóa đơn chính thức đến. | Theo dõi advance, bù trừ có chứng từ và đối soát số dư. |
| **Ngoại tệ** | Chênh lệch tỷ giá, phí và thời điểm quy đổi. | Chính sách tỷ giá theo ngày/sự kiện, hạch toán chênh lệch và đối chiếu tiền tệ gốc. |
| **Thanh toán bị ngân hàng từ chối** | ERP có thể đã giảm công nợ nhưng tiền chưa đi. | Nhận trạng thái lỗi, đảo/cập nhật bút toán theo thiết kế, xác minh trước khi gửi lại. |
| **Giao dịch kỳ cũ khi cutover** | Nguy cơ nhập cả PO, GR, AP nhưng thiếu quan hệ hoặc trùng thanh toán. | Chốt chính xác phạm vi open items, trạng thái từng chứng từ, đối soát nguồn–đích và ngày cắt chuyển. |

Đối với mỗi ngoại lệ, tài liệu thiết kế nên có **điều kiện kích hoạt, người xử lý, trạng thái chặn, thao tác được phép, dữ liệu cần lưu, người phê duyệt, SLA xử lý và dấu vết kiểm toán**. Không đủ nếu chỉ vẽ luồng chuẩn.

## 10. Vai trò, phân quyền và kiểm soát xuyên phòng ban

### 10.1. Ai chịu trách nhiệm ở từng chặng?

| Chặng | Người thực hiện chủ yếu | Người xác nhận/phê duyệt trong phạm vi |
|---|---|---|
| Đề xuất PR | Đơn vị sử dụng | Quản lý nhu cầu và ngân sách được ủy quyền. |
| Chọn nguồn cung, phát hành PO | Procurement | Cấp duyệt PO theo hạn mức/chính sách. |
| Tạo/sửa hồ sơ nhà cung cấp | Quản trị master data | Người kiểm tra và duyệt độc lập, có kiểm soát thông tin ngân hàng. |
| Nhận hàng/SES | Kho hoặc chủ dịch vụ | Người chấp nhận số lượng/chất lượng hoặc khối lượng dịch vụ. |
| Tiếp nhận và kiểm hóa đơn | AP | Chủ xử lý sai lệch và người có quyền chấp nhận ngoại lệ; người ghi sổ theo phân quyền. |
| Chạy đề xuất thanh toán | AP/ngân quỹ | Người duyệt chi độc lập; người duyệt giao dịch ngân hàng theo quy chế. |
| Đối soát ngân hàng, chốt AP | Ngân quỹ/kế toán | Người soát xét theo quy trình kế toán và kiểm soát nội bộ. |
| Kiểm soát xuyên P2P | Risk/Compliance/IT Security | Chủ kiểm soát, chủ quy trình và cấp quyết định đúng thẩm quyền. |

**Phân nhiệm (Segregation of Duties – SoD)** cần ngăn hoặc kiểm soát các tổ hợp quyền xung đột, ví dụ:

- Người tạo nhà cung cấp hoặc sửa tài khoản ngân hàng **đồng thời** phê duyệt thanh toán tới nhà cung cấp đó.
- Người tạo PR **đồng thời** tự duyệt khoản mua vượt hạn mức của mình.
- Người ghi GR **đồng thời** tạo hóa đơn và gỡ mọi chặn đối chiếu mà không có kiểm tra độc lập.
- Người chuẩn bị payment run **đồng thời** tự phê duyệt tại ngân hàng khi chính sách yêu cầu hai người.

Doanh nghiệp nhỏ có thể khó tách hoàn toàn nhân sự; khi đó cần **kiểm soát bù đắp** có hiệu lực, chẳng hạn duyệt độc lập theo ngưỡng, báo cáo giao dịch bất thường và kiểm tra sau định kỳ. Chỉ chấp nhận khi chủ sở hữu kiểm soát có thẩm quyền phê duyệt, không tự viện lý do “thiếu người”.

### 10.2. Quy tắc phân quyền cần gắn với dữ liệu tổ chức

Hạn mức duyệt có thể phụ thuộc **pháp nhân, đơn vị, cost center, loại hàng, giá trị, tiền tệ, loại PO và cấp người dùng**. Một quản lý kho có quyền ghi nhận GR tại kho A không mặc nhiên được chỉnh dữ liệu ngân hàng của nhà cung cấp hoặc duyệt thanh toán từ pháp nhân B.

Khi triển khai, phải kiểm thử cả **quyền chức năng** (người dùng làm được thao tác gì) và **quyền dữ liệu** (họ nhìn/sửa được chứng từ của đơn vị nào). Role matrix, SoD report, lịch sử ủy quyền và các trường hợp vượt hạn mức là bằng chứng cần chuẩn bị cho UAT.

## 11. Mô hình dữ liệu và các điểm tích hợp trong ERP

### 11.1. Dữ liệu chủ và dữ liệu giao dịch

**Dữ liệu chủ** gồm nhà cung cấp, vật tư/dịch vụ, đơn vị tính và quy đổi, kho, pháp nhân, tài khoản kế toán, cost center, mã thuế, điều khoản thanh toán và ngân hàng. **Dữ liệu giao dịch** gồm PR, PO, xác nhận nhà cung cấp, GR/SES, phiếu trả hàng, hóa đơn, credit note, AP open item, payment và bank statement.

Các khóa liên kết cần được giữ xuyên hệ thống:

| Liên kết | Vai trò |
|---|---|
| PR ID → PO ID/line | Biết nhu cầu đã được mua bằng đơn nào. |
| PO ID/line → GR ID/line | Xác nhận hàng/dịch vụ nào đã được nhận. |
| PO/GR/SES → Invoice ID/line | Kiểm soát số lượng và giá trị đã được hóa đơn. |
| Invoice ID → AP item → Payment ID | Theo dõi nghĩa vụ, phần đã thanh toán và phần còn mở. |
| Payment ID → Bank reference → Statement line | Chứng minh giao dịch tiền đã được thực hiện/đối soát. |

Với giao dịch nhiều hệ thống, cần **định danh bất biến** hoặc bảng mapping khóa nguồn–đích. Không dùng mỗi số chứng từ hiển thị nếu số đó có thể trùng giữa các pháp nhân hoặc năm tài chính.

### 11.2. Các điểm tích hợp phổ biến

| Kết nối | Dữ liệu/sự kiện | Điều kiện cần kiểm tra |
|---|---|---|
| ERP ↔ hệ thống đề nghị mua/e-procurement | PR, phê duyệt, nhà cung cấp, PO và trạng thái. | Người sở hữu nguồn dữ liệu, phiên bản, tính nhất quán sau sửa/hủy. |
| ERP ↔ WMS/kho | PO giao kho, GR, trả hàng, lô/serial, số lượng. | Quy đổi đơn vị, không ghi trùng GR, retry và đối soát số lượng. |
| ERP ↔ hệ thống hóa đơn/OCR | Dữ liệu hóa đơn, file đính kèm, tình trạng xác thực. | Trùng chứng từ, lỗi parse, thuế, thông tin nhà cung cấp và nhật ký sửa. |
| ERP ↔ ngân hàng | Payment instruction, trạng thái chấp nhận/xử lý, sao kê. | Phân quyền, ký số nếu áp dụng, chống gửi trùng, trạng thái quyết toán và đối soát. |
| ERP ↔ GL/báo cáo | GR/IR, AP, thuế, tỷ giá, chi phí, thanh toán. | Định khoản đúng kỳ/pháp nhân, cân đối tổng, xử lý đảo và đối soát. |

### 11.3. Chống xử lý trùng và mất giao dịch

Một hệ thống nguồn có thể gửi thông điệp lại sau khi timeout trong khi bên đích **đã ghi nhận**. Tích hợp cần dùng mã yêu cầu duy nhất, cơ chế **idempotency** (xử lý lại không tạo chứng từ kinh tế lần hai), log trạng thái, retry có giới hạn và hàng đợi lỗi để con người xử lý.

Ví dụ WMS gửi GR 60 đơn vị với khóa sự kiện **WMS-GR-008**. ERP đã nhận nhưng trả lời timeout; WMS gửi lại **cùng khóa**. ERP phải nhận ra đây là cùng một sự kiện, không sinh GR 60 lần thứ hai. Khi sự kiện thực sự được chỉnh sửa hoặc đảo, cần dùng message/event có loại nghiệp vụ riêng, không sửa ngầm event cũ.

Với ngân hàng, ý nghĩa “accepted” chỉ là nhận lệnh hay hoàn tất tiền phải được làm rõ theo giao thức. Hệ thống cần phân biệt **khởi tạo giao dịch, chấp nhận xử lý, thành công, bị trả lại và đã đối soát**.

## 12. Thiết kế P2P cho nhiều pháp nhân và ngoại tệ

Trong doanh nghiệp có nhiều công ty, cùng một nhà cung cấp có thể giao dịch với nhiều **pháp nhân mua**. Chính sách dữ liệu có thể cho phép dùng chung một bản master nhưng các điều khoản thanh toán, tài khoản kế toán hoặc giới hạn kiểm soát có thể khác theo pháp nhân. PO, GR, invoice, AP và payment phải phản ánh **đúng chủ thể giao dịch** theo hợp đồng và quy định.

Các câu hỏi cần khảo sát:

1. Nhà cung cấp được dùng chung hay mở theo từng pháp nhân? Ai được xem/chỉnh thông tin nhạy cảm?
2. Có trung tâm dịch vụ dùng chung (shared service) nhập hóa đơn và thực hiện payment run thay nhiều pháp nhân không? Quyền xử lý phải giới hạn theo công ty và ủy quyền nào?
3. Cách phân bổ chi phí dùng chung giữa đơn vị; có cần giao dịch liên công ty và đối soát riêng không?
4. Các đồng tiền PO, invoice, đồng tiền sổ cái và đồng tiền trả tiền có thể khác nhau không? Tỷ giá lấy tại thời điểm nào và ai chịu phí?
5. Cần quy tắc thuế, báo cáo, hóa đơn điện tử và lưu trữ nào tại từng địa bàn hoạt động? Pháp chế/thuế/tài chính phải xác nhận theo quy định hiện hành.

**Không được tự chuyển tiền từ pháp nhân khác chỉ vì cả hai cùng thuộc tập đoàn.** Nếu có thanh toán hộ hoặc settlement tập trung, doanh nghiệp phải thiết kế quan hệ pháp lý, bút toán liên công ty, quyền ngân hàng và kiểm soát phê duyệt phù hợp.

## 13. Tình huống xuyên suốt: mua 100 linh kiện, giao hai đợt

### 13.1. Dữ kiện minh họa

Doanh nghiệp giả định **An Bình**, pháp nhân **AB-VN**, mua cho kho **K01**:

- PR đã được duyệt để mua **100 linh kiện A**, đơn giá **200.000 VND/đơn vị, chưa thuế**.
- PO **PO-001** đặt **100 đơn vị**, tổng giá trị trước thuế **20.000.000 VND**.
- Thuế GTGT **giả định 10%**, đủ điều kiện khấu trừ, không có phí/chiết khấu; thông số này chỉ để thực hành phép tính, không phải khẳng định thuế suất thực tế.
- Nhà cung cấp giao đợt 1 **60 đơn vị** đạt chất lượng, kho ghi **GR-001 = 60 đơn vị**.
- Nhà cung cấp gửi nhầm hóa đơn **INV-ERR = 65 đơn vị** theo giá PO; chưa có hóa đơn hợp lệ khác.
- Nhà cung cấp hủy/điều chỉnh hợp lệ chứng từ sai theo quy định và phát hành **INV-001 = 60 đơn vị** đúng giá.
- Sau đó giao đợt 2 **40 đơn vị**, kho ghi **GR-002 = 40 đơn vị** và nhận hóa đơn hợp lệ **INV-002 = 40 đơn vị**.
- Hai hóa đơn chỉ được thanh toán sau khi đạt kiểm tra và được duyệt theo chính sách.

### 13.2. Lần đối chiếu đầu tiên

Khi **INV-ERR** yêu cầu 65 đơn vị:

| Khoản | Công thức | Kết quả |
|---|---|---:|
| Số lượng PO | Đã đặt | 100 đơn vị |
| Đã nhận ròng | GR-001 | 60 đơn vị |
| Số lượng hóa đơn ban đầu | INV-ERR | 65 đơn vị |
| **Chênh lệch vượt nhận** | 65 − 60 | **5 đơn vị** |
| **Giá trị chưa có GR tương ứng** | 5 × 200.000 | **1.000.000 VND trước thuế** |

**Kết luận:** invoice ban đầu không đạt 3-way matching theo điều kiện dung sai **0 đơn vị** của ví dụ. Hệ thống giữ xử lý/giữ thanh toán, AP và mua sắm liên hệ nhà cung cấp để điều chỉnh chứng từ đúng quy định; kho **không ghi GR khống thêm 5**.

### 13.3. Sau điều chỉnh và nhận đủ hàng

| Chứng từ | Số lượng | Tiền trước thuế | Thuế giả định 10% | Tổng thanh toán |
|---|---:|---:|---:|---:|
| GR-001 / INV-001 | 60 | 12.000.000 | 1.200.000 | 13.200.000 VND |
| GR-002 / INV-002 | 40 | 8.000.000 | 800.000 | 8.800.000 VND |
| **Tổng PO đã nhận và hóa đơn hợp lệ** | **100** | **20.000.000** | **2.000.000** | **22.000.000 VND** |

Các giá trị GR trong bảng được quy ra giá trị trước thuế theo PO; **GR không phải hóa đơn tính thuế**. Sau khi ghi nhận đủ và thanh toán đúng cả hai hóa đơn: **số lượng PO còn nhận = 0**, **số lượng còn hóa đơn = 0**, **AP mở của hai hóa đơn = 0** (giả định không có khoản điều chỉnh khác), còn dòng tiền **22.000.000 VND** phải được đối soát với ngân hàng.

Nếu mới thanh toán INV-001, **AP còn mở = 8.800.000 VND** cho INV-002. Đừng đánh dấu toàn PO đã thanh toán chỉ vì một hóa đơn đã chi xong.

### 13.4. Truy vết và trách nhiệm từng phòng ban

| Thời điểm | Chứng từ/bằng chứng | Ai xác nhận | Lỗi nào phải phát hiện |
|---|---|---|---|
| Đề nghị và phê duyệt mua | PR, dự toán và hạn mức | Bộ phận yêu cầu, người có thẩm quyền | Mua ngoài ngân sách, chia nhỏ yêu cầu. |
| Chọn nguồn cung và đặt hàng | Nhà cung cấp hợp lệ, PO-001 | Mua sắm và người duyệt PO | Sai nhà cung cấp, giá, đơn vị tính. |
| Giao đợt 1 | GR-001, chứng cứ chất lượng | Kho/người nhận | Ghi nhận đủ 100 khi thực nhận 60. |
| Nhận hóa đơn sai | INV-ERR, báo cáo matching exception | AP, mua sắm và chủ ngoại lệ | Vượt GR 5 đơn vị hoặc hóa đơn trùng. |
| Nhận hóa đơn đúng | INV-001, INV-002 và kiểm tra thuế | AP | Sai tiền, sai pháp nhân, sai điều khoản. |
| Thanh toán | Payment approval, bank reference | Ngân quỹ/người duyệt chi | Trả hóa đơn sai, chuyển sai tài khoản. |
| Đối soát và đóng | Bank statement, AP/GR-IR aging | Kế toán ngân hàng/AP và người soát xét | Trạng thái “đã gửi” nhưng chưa thực trả, AP còn mở. |

## 14. Chuyển quy trình P2P thành yêu cầu ERP và kế hoạch kiểm thử

### 14.1. Tập yêu cầu minh họa có thể kiểm chứng

| Requirement ID | Yêu cầu | Bằng chứng xác minh |
|---|---|---|
| **P2P-REQ-01** | PR có ngân sách, pháp nhân/cost center và tuyến phê duyệt theo hạn mức; không được tự duyệt khi vượt quyền. | Tạo PR trong/ngoài hạn mức, thử với người không có quyền. |
| **P2P-REQ-02** | PO giữ được quan hệ với PR, báo giá/hợp đồng và ghi log thay đổi sau duyệt. | Demo PO từ PR, sửa giá sau duyệt, xem lịch sử. |
| **P2P-REQ-03** | Hỗ trợ GR từng phần, trả lại/đảo GR và số lượng PO còn mở. | Đặt 100, nhận 60, trả 10, kiểm số còn nhận theo quy tắc. |
| **P2P-REQ-04** | Với dịch vụ, cho phép xác nhận khối lượng bằng SES trước khi chấp nhận hóa đơn khi chính sách yêu cầu. | SES 60%/hóa đơn 80%, xác nhận trạng thái chặn. |
| **P2P-REQ-05** | Hỗ trợ 3-way matching theo PO line và lượng đã nhận ròng; kiểm giá và dung sai. | Chạy tình huống INV-ERR 65 vs GR 60, có lý do giữ hóa đơn. |
| **P2P-REQ-06** | Kiểm tra hóa đơn trùng theo pháp nhân, nhà cung cấp và số hóa đơn được chuẩn hóa. | Nạp lại hóa đơn cùng nội dung qua kênh khác, không phát sinh AP trùng. |
| **P2P-REQ-07** | Áp dụng maker-checker khi thay đổi thông tin ngân hàng nhà cung cấp. | Một người sửa và cố gắng tự duyệt; kiểm audit. |
| **P2P-REQ-08** | Payment run chỉ chọn AP đủ điều kiện, có người duyệt độc lập và trạng thái ngân hàng rõ. | Hóa đơn bị block không vào danh sách chi; thử payment rejection. |
| **P2P-REQ-09** | Cho phép đối soát GR/IR, AP và bank statement theo pháp nhân, kỳ và tiền tệ. | Báo cáo aging và truy ngược từng chênh lệch về chứng từ. |
| **P2P-REQ-10** | Tích hợp kho/ngân hàng có xử lý lại an toàn, không nhân đôi GR hoặc lệnh chi. | Mô phỏng timeout, retry cùng khóa, kiểm chỉ một giao dịch kinh tế. |

Khi đánh giá giải pháp, cần yêu cầu nhà cung cấp nêu tính năng **sẵn có / cấu hình / mở rộng / bên thứ ba**, phụ thuộc, chi phí và giới hạn; các yêu cầu được chủ quy trình phê duyệt phải liên kết sang thiết kế, cấu hình, SIT, UAT và hồ sơ nghiệm thu.

### 14.2. Các kịch bản SIT/UAT bắt buộc cân nhắc

1. **Happy path:** PR duyệt → PO → GR đủ → hóa đơn đúng → payment → bank reconciliation.
2. **Partial receipt:** hai đợt GR và hóa đơn tương ứng; theo dõi lượng PO và AP còn mở.
3. **Over-invoice / price variance:** hóa đơn vượt lượng nhận, đơn giá vượt dung sai; chặn đúng và có người chịu trách nhiệm.
4. **Returns:** hàng không đạt và trả lại trước/sau hóa đơn; credit note, GR/IR và AP phù hợp.
5. **Non-PO service:** SES và hóa đơn dịch vụ theo nhánh chính sách; quyền duyệt không vượt hạn mức.
6. **Duplicate invoice:** nạp lại hóa đơn bằng kênh khác hoặc số hóa đơn có ký tự/định dạng khác.
7. **Bank data change:** sửa tài khoản nhận tiền ngay trước payment run; kiểm tra xác minh và phân nhiệm.
8. **Payment partial / rejection:** trả một phần, gửi ngân hàng lỗi, trả về và gửi lại có chống trùng.
9. **Cross-company / foreign currency:** phân quyền pháp nhân, đồng tiền/định khoản và chênh lệch tỷ giá theo chính sách.
10. **Integration failure:** WMS/ERP mất kết nối, gửi lại GR, phục hồi mà không nhân đôi.
11. **Period close:** GR chưa có invoice, invoice đến sau khóa kỳ, AP aging và đối soát GR/IR.
12. **Role negative tests:** người không được duyệt PO, sửa tài khoản nhà cung cấp, gỡ invoice block hoặc phát lệnh chi bị từ chối.

SIT chứng minh luồng và hệ thống tích hợp hoạt động theo đặc tả. **UAT do chủ quy trình nghiệp vụ xác nhận** theo tiêu chí chấp nhận, trong khi tài chính, Data Owner, IT và chủ kiểm soát xác nhận lĩnh vực tương ứng. Kết quả UAT đạt **không thay thế** đối soát migration và quyết định go-live.

## 15. Chuyển đổi dữ liệu P2P và các điểm kiểm soát cutover

Đến lúc chuyển hệ thống, không thể chỉ nạp số dư tài khoản tổng hợp. Dự án phải xác định **đơn mua còn mở, lần nhận hàng chưa có hóa đơn, hóa đơn chưa thanh toán hoặc thanh toán một phần, credit note, ứng trước, hồ sơ nhà cung cấp, dữ liệu ngân hàng và trạng thái giao dịch tích hợp**.

### 15.1. Chốt phạm vi dữ liệu mở

| Loại dữ liệu | Phải làm rõ trước migration | Kiểm tra sau nạp |
|---|---|---|
| Supplier master | Chủ thể pháp lý, trùng lặp, tài khoản ngân hàng, trạng thái chặn. | Số bản ghi, mapping, kiểm tra quyền sửa và mẫu thông tin nhạy cảm. |
| Open PR/PO | PO nào tiếp tục dùng, PO nào đóng ở hệ cũ, số còn nhận/hóa đơn. | Không tái mua phần đã nhận; tổng open value theo pháp nhân. |
| GR chưa có invoice | GR/IR và chứng từ liên kết, số lượng và giá trị. | Có thể đối chiếu hóa đơn sau go-live mà không ghi GR lần hai. |
| AP open items | Số dư theo hóa đơn/nhà cung cấp/tiền tệ, hạn thanh toán và phần đã trả. | Tổng AP nguồn–đích và phân tích từng chênh lệch. |
| Credit note/advance | Đã bù trừ phần nào, còn treo khoản nào. | Không khấu trừ hai lần hoặc mất khoản ứng trước. |
| Payment in transit | Lệnh đã gửi, chưa có sao kê xác nhận tại thời điểm cutover. | Không gửi lại lệnh và không tất toán sai nghĩa vụ. |

**Điểm nguy hiểm nhất:** cùng một hóa đơn có thể được nạp thành AP mở trong ERP mới trong khi lệnh thanh toán từ hệ cũ vẫn đang xử lý. Cần chốt rõ **cửa sổ đóng băng thanh toán, ngày cắt, ai được phép chạy payment run và cơ chế đối chiếu bank statement sau cutover**.

### 15.2. Tiêu chí sẵn sàng go-live cho P2P

Trước go/no-go, chủ quy trình P2P, tài chính, dữ liệu, IT và vận hành cần có bằng chứng về:

- Các luồng mua, nhận, invoice matching, AP, thanh toán và ngân hàng trọng yếu đã được kiểm thử và nghiệm thu theo phạm vi.
- Role matrix/SoD, ngân sách, quyền duyệt và dữ liệu ngân hàng nhà cung cấp đã được rà soát.
- Số dư AP, GR/IR và chứng từ mở được đối soát với hệ cũ; mọi chênh lệch có chủ sở hữu, mức trọng yếu và quyết định xử lý hợp lệ.
- Payment connectivity và cơ chế phản hồi ngân hàng đã được kiểm chứng; có hướng xử lý khi lệnh đang xử lý hoặc thất bại.
- Có kịch bản cutover, người thực hiện, điểm dừng/khôi phục, diễn tập, hotline/hypercare và lịch đóng kỳ đầu tiên.

Khi còn sai lệch công nợ trọng yếu không giải trình, không đủ phân quyền thanh toán hoặc thiếu năng lực phục hồi, phải chuyển đến cấp go/no-go theo cơ chế quản trị. Không hạ điều kiện chỉ vì mốc triển khai đã gần.

## 16. KPI theo dõi P2P sau triển khai

| Chỉ số | Cách tính gợi ý | Cách diễn giải thận trọng |
|---|---|---|
| **PR-to-PO lead time** | Thời gian từ PR đủ điều kiện đến PO phát hành, tính theo lịch được chọn. | Tách thời gian chờ duyệt, chờ báo giá và chờ thông tin thiếu. |
| **PO-to-GR lead time** | Thời gian từ phát hành PO đến nhận hàng/dịch vụ theo mốc đã hẹn. | Tách nguyên nhân do nhà cung cấp, logistics hoặc chậm xác nhận. |
| **Invoice first-pass match rate** | Số hóa đơn đạt đối chiếu lần đầu / số hóa đơn đủ điều kiện được kiểm tra trong kỳ. | Định nghĩa rõ 2-way/3-way, ngoại lệ non-PO và hóa đơn trùng. |
| **Invoice exception rate** | Số hóa đơn có ngoại lệ / tổng hóa đơn được xử lý trong kỳ. | Cần phân loại theo thiếu GR, giá, dữ liệu thuế, nhà cung cấp, quyền. |
| **Blocked invoice aging** | Số ngày tồn tại từ khi chặn đến khi giải quyết. | Đừng tính hóa đơn “đã xóa” là giải quyết thành công nếu chưa có lý do hợp lệ. |
| **On-time payment rate** | Số khoản chi đủ điều kiện được trả trong hạn / số khoản đến hạn đủ điều kiện. | Tách khoản đang tranh chấp và khoản bị chặn hợp lệ; đo trên trạng thái ngân hàng xác nhận. |
| **GR/IR aging and variance** | Giá trị GR/IR chưa đối chiếu theo nhóm ngày và nguyên nhân. | Giá trị tăng có thể do mùa vụ; kiểm theo pháp nhân, nhà cung cấp, kỳ. |
| **Duplicate payment incidents** | Số trường hợp chi trùng được xác minh và tổng giá trị. | Nên kiểm cả cảnh báo bị chặn thành công và sai sót đã xảy ra. |
| **AP aging / DPO** | Tuổi nợ AP hoặc DPO theo quy tắc tài chính đã phê duyệt. | Không dùng một chỉ số riêng lẻ để khuyến khích cố ý trả chậm gây vi phạm hợp đồng. |

Trước khi đo cải thiện sau ERP, cần chốt **baseline, kỳ đo, đơn vị thời gian, cách loại trừ và nguồn dữ liệu**. Ví dụ tăng first-pass match rate có thể đến từ cải thiện PO/GR, nhưng cũng có thể đến từ việc hạ ngưỡng kiểm soát không phù hợp; phải xem đồng thời tỷ lệ ngoại lệ, số sai sót thực tế và kiểm soát.

## 17. Bài thực hành: xác định điểm chặn trong luồng mua hàng

### Đề bài

Doanh nghiệp giả định **Hải Minh** mua **80 thiết bị B**, giá PO đã duyệt **500.000 VND/thiết bị, chưa thuế**. Chính sách trong bài là **3-way matching**, dung sai số lượng và giá **0%**, thuế giả định **10%** và được khấu trừ nếu chứng từ hợp lệ. Đến cuối tuần:

1. Kho chỉ nhận **50 thiết bị** đạt chất lượng và có GR hợp lệ.
2. Nhà cung cấp gửi hóa đơn cho **55 thiết bị**, đơn giá **520.000 VND/thiết bị**, chưa thuế.
3. Một nhân viên AP được đề nghị “ghi nhận đủ 55 đã nhận” để kịp thanh toán.
4. Cùng ngày, có email yêu cầu đổi số tài khoản ngân hàng nhà cung cấp trước khi chuyển tiền; chưa có bằng chứng xác minh độc lập.

Hãy trả lời:

- (a) Có **bao nhiêu thiết bị vượt số lượng nhận**, đơn giá hóa đơn lệch bao nhiêu so với PO và giá trị hóa đơn sai lệch ở các điểm nào?
- (b) Ai được xác nhận GR, ai xử lý sai hóa đơn, ai xác minh dữ liệu nhà cung cấp và ai duyệt chi?
- (c) Quy trình ERP cần **chặn những thao tác nào** trước khi có chứng từ sửa và phê duyệt hợp lệ?
- (d) Sau khi nhà cung cấp điều chỉnh hóa đơn còn **50 thiết bị × 500.000 VND**, tính tiền trước thuế, thuế và tổng phải trả.
- (e) Nếu một lệnh chi được gửi nhưng ngân hàng trả về mã timeout, có được lập ngay lệnh mới không? Cần bằng chứng nào?

### Gợi ý tự đối chiếu

**Số lượng vượt nhận = 55 − 50 = 5 thiết bị.** **Chênh đơn giá = 520.000 − 500.000 = 20.000 VND/thiết bị**, tương ứng **4% giá PO**. Giá trị chưa thuế của hóa đơn gốc **55 × 520.000 = 28.600.000 VND**, còn giá trị theo GR và PO hợp lệ là **50 × 500.000 = 25.000.000 VND**. Chênh lệch tổng **3.600.000 VND** có thể phân rã nhất quán thành **5 thiết bị vượt nhận × 520.000 = 2.600.000 VND** cộng **50 thiết bị đã nhận × 20.000 VND chênh giá = 1.000.000 VND**.

Với hóa đơn điều chỉnh hợp lệ **50 × 500.000**, giá trước thuế **25.000.000 VND**, thuế giả định **2.500.000 VND**, tổng thanh toán **27.500.000 VND**. PO còn **30 thiết bị** chưa nhận và không được thanh toán chỉ vì vẫn nằm trong số lượng đặt.

Kho xác nhận GR theo thực tế 50; AP và mua sắm cùng nhà cung cấp xử lý sai hóa đơn, chủ dữ liệu nhà cung cấp và người kiểm tra độc lập xác minh thay đổi ngân hàng; người duyệt chi theo ma trận thẩm quyền chỉ phê duyệt sau khi giải quyết các điều kiện chặn. **Không ghi nhận GR khống**, không sửa PO để hợp hóa đơn và không thay dữ liệu ngân hàng chỉ dựa trên email. Với timeout ngân hàng, phải kiểm tra trạng thái lệnh gốc và **mã giao dịch/idempotency** trước khi cân nhắc phát lại để tránh chi trùng.

## 18. Checklist rà soát khi khảo sát, thiết kế và nghiệm thu P2P

- [ ] Ranh giới **PR → PO → GR/SES → hóa đơn → AP → payment → bank reconciliation** được chốt, kể cả từng nhánh ngoại lệ.
- [ ] Quy trình, chủ dữ liệu và người có thẩm quyền của mua sắm, kho, tài chính, ngân quỹ, IT và kiểm soát được xác định.
- [ ] Mã nhà cung cấp, vật tư, đơn vị tính, pháp nhân, kho, cost center, tài khoản kế toán và điều khoản thanh toán thống nhất.
- [ ] Tuyến duyệt PR/PO và ngân sách được kiểm thử theo hạn mức, loại chi, pháp nhân và phân nhiệm.
- [ ] GR/SES phản ánh **sự kiện thực tế**, có xử lý nhận từng phần, hàng lỗi, trả lại, đảo và chất lượng.
- [ ] Đối chiếu 2/3/4 chiều được chọn đúng loại giao dịch; dung sai có thẩm quyền và lý do giữ hóa đơn được lưu vết.
- [ ] Có kiểm tra hóa đơn trùng, hóa đơn không PO hợp lệ, credit note, ứng trước và hóa đơn ngoài kỳ.
- [ ] Các tổ hợp quyền xung đột, đặc biệt sửa thông tin ngân hàng – duyệt thanh toán, có kiểm soát và bằng chứng thử âm tính.
- [ ] AP, GR/IR và báo cáo tuổi nợ truy được đến chứng từ, hỗ trợ đối soát và khóa kỳ.
- [ ] Payment proposal, approval, lệnh ngân hàng, trạng thái thực trả, khoản trả về và đối soát sao kê được phân biệt.
- [ ] Tích hợp WMS, hóa đơn, ngân hàng có định danh giao dịch, xử lý lỗi, retry và chống ghi nhận trùng.
- [ ] Dữ liệu mở khi cutover gồm PO/GR/AP/advance/payment in transit, có ngày cắt và đối soát nguồn–đích.
- [ ] SIT/UAT có **happy path, trường hợp sai lệch, phân quyền, lỗi tích hợp và thanh toán lỗi**, với bằng chứng rõ.
- [ ] Các điều kiện chặn go-live, đầu mối hypercare và lịch xử lý kỳ kế toán đầu tiên được xác nhận.

**Kết luận:** P2P là một chuỗi giao dịch và kiểm soát liên phòng ban, không chỉ là chức năng đặt mua hay ghi hóa đơn. Doanh nghiệp chỉ kiểm soát được chi phí và công nợ khi **nhu cầu, PO, khối lượng đã nhận, hóa đơn, phê duyệt và tiền thực trả** liên kết được với nhau trên dữ liệu đúng, quyền phù hợp và dấu vết có thể đối soát. Đó cũng là căn cứ để triển khai ERP từ thiết kế đến SIT/UAT, migration, go-live và vận hành ổn định.
