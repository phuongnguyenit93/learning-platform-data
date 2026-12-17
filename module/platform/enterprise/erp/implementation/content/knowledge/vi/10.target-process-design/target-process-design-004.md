# Xử lý ngoại lệ, trả lại, hủy và sửa chứng từ

## 1. Vì sao quy trình đích phải thiết kế cả đường đi ngoại lệ?

Khi triển khai ERP, nhóm nghiệp vụ thường mô tả rất rõ đường đi thông thường: tạo đơn mua → nhận hàng → ghi nhận hóa đơn → thanh toán; hoặc nhận đơn bán → giao hàng → xuất hóa đơn → thu tiền. Nhưng hoạt động thực tế không luôn diễn ra đúng như kế hoạch. Hàng giao có thể thiếu hoặc lỗi, hóa đơn có thể sai mã thuế, khách trả hàng sau khi đã thanh toán, người dùng có thể hủy nhầm đơn, giao diện có thể gửi trùng chứng từ, hoặc kế toán phát hiện sai lệch sau khi kỳ đã khóa.

Nếu thiết kế To-Be chỉ có luồng “thành công”, người dùng sẽ tự xử lý ngoại lệ bằng Excel, nhập bút toán thủ công thiếu căn cứ, sửa trực tiếp dữ liệu hoặc yêu cầu quản trị viên mở quyền đặc biệt. Hậu quả có thể là **lệch tồn kho, công nợ không đối soát được, bút toán mất dấu vết, kiểm soát bị vượt qua và khó nghiệm thu ERP**.

Trong phạm vi dịch vụ **ERP_IMPLEMENTATION**, việc thiết kế ngoại lệ phải được thực hiện đồng bộ với lựa chọn giải pháp, khảo sát fit–gap, cấu hình, tích hợp, phân quyền, di chuyển dữ liệu, SIT/UAT liên phòng ban và chuyển đổi hệ thống. Chủ đề **“Xử lý ngoại lệ, trả lại, hủy và sửa chứng từ”** thuộc chương **“Thiết kế quy trình đích”** nhằm xác định trước các nguyên tắc, vai trò và bằng chứng để xử lý đúng khi thực tế khác quy trình chuẩn.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **ngoại lệ**, **trả lại**, **hủy**, **sửa chứng từ**, **đảo giao dịch** và **chứng từ điều chỉnh**.
2. Lựa chọn cách xử lý dựa trên **trạng thái chứng từ, tác động xuống hệ thống khác, kỳ kế toán và quyền phê duyệt**.
3. Thiết kế quy trình trả hàng từ yêu cầu, phê duyệt, nhận/đưa hàng về kho, xử lý hóa đơn/công nợ, hoàn tiền đến đối soát.
4. Ngăn việc xóa dấu vết, ghi nhận trùng hoặc sửa chứng từ đã phát sinh ảnh hưởng kế toán mà không có kiểm soát.
5. Xây dựng ma trận ngoại lệ, RACI, tiêu chí hoàn thành, hồ sơ xử lý và bộ ca SIT/UAT có thể tái hiện.
6. Xác định những ngoại lệ nào thuộc cấu hình chuẩn, cần tích hợp hoặc phải đưa vào đánh giá fit–gap và kế hoạch hỗ trợ vận hành.

## 2. Thuật ngữ và nguyên tắc phân biệt

| Khái niệm | Bản chất | Ví dụ | Điểm kiểm soát |
| --- | --- | --- | --- |
| **Ngoại lệ nghiệp vụ (business exception)** | Tình huống khác quy tắc hoặc luồng chuẩn; chưa chắc là lỗi hệ thống | Hóa đơn nhà cung cấp đến trước hàng; khách nhận thiếu | Phân loại nguyên nhân, mức ảnh hưởng, người xử lý và điều kiện cho phép |
| **Trả lại (return)** | Đảo chiều một phần hoặc toàn bộ luồng hàng/dịch vụ đã giao nhận theo chính sách | Khách trả 5 sản phẩm; trả hàng lỗi cho nhà cung cấp | Truy chứng từ gốc, QC, quyền sở hữu hàng, trạng thái kho, công nợ |
| **Hủy trước khi có hiệu lực (cancel/void)** | Kết thúc một chứng từ chưa phát sinh nghĩa vụ hoặc ảnh hưởng không thể xóa trực tiếp | Hủy đơn bán nháp chưa giao và chưa phát hành hóa đơn | Kiểm tra phụ thuộc, quyền, lý do và lịch sử hủy |
| **Đảo giao dịch (reversal)** | Tạo nghiệp vụ đối ứng để triệt tiêu tác động đã ghi nhận theo quy tắc | Đảo bút toán sai; đảo xuất kho khi thỏa điều kiện | Phải giữ chứng từ gốc, quan hệ đối ứng, kỳ và bằng chứng phê duyệt |
| **Sửa chứng từ (edit/amend)** | Thay đổi trường được phép trên chứng từ theo trạng thái và chính sách | Sửa ghi chú của PO nháp; điều chỉnh ngày giao dự kiến | Giới hạn trường sửa, quyền, phiên bản và khả năng kiểm toán |
| **Chứng từ điều chỉnh** | Chứng từ mới hợp lệ làm tăng/giảm hoặc hiệu chỉnh tác động của chứng từ gốc | Credit note, debit note, hóa đơn điều chỉnh, bút toán điều chỉnh | Tuân thủ nghiệp vụ, kế toán, thuế và quy định địa phương |
| **Khắc phục kỹ thuật (technical correction)** | Xử lý lỗi hệ thống, mapping, tích hợp hoặc dữ liệu do cơ chế kỹ thuật | Giao diện gửi lặp một đơn; lỗi mã đơn vị tính | Sửa nguồn gây lỗi, không tạo trùng, thử lại và đối soát |
| **Ngoại lệ được phê duyệt (approved exception)** | Khác biệt được người có thẩm quyền chấp nhận trong giới hạn đã quy định | Cho phép giao thiếu với kế hoạch giao bù | Lý do, thời hạn, giới hạn, người ký và biện pháp kiểm soát |

**“Hủy” và “đảo” không đồng nghĩa với “xóa”.** Khi đã có phiếu xuất, sổ cái, hóa đơn hoặc giao dịch ở hệ thống bên ngoài, không được mặc nhiên xóa chứng từ gốc cho đến khi biến mất. Phương án hợp lệ thường phải giữ **lịch sử bất biến hoặc lịch sử có thể truy vết** và tạo bút toán/chứng từ điều chỉnh phù hợp.

Các yêu cầu pháp lý về hóa đơn điện tử, thuế, lưu trữ sổ sách, hủy và điều chỉnh có thể khác theo quốc gia, loại chứng từ và thời điểm. Bài này mô tả **nguyên tắc thiết kế ERP**, còn quyết định nghiệp vụ chi tiết phải được chủ quy trình, kế toán, thuế và pháp chế xác nhận theo quy định áp dụng.

## 3. Năm nguyên tắc thiết kế quy trình xử lý ngoại lệ

### 3.1. Đúng trạng thái trước khi quyết định cách sửa

Một đơn mua ở trạng thái nháp có thể sửa nhiều trường; đơn đã duyệt thường phải kiểm soát thay đổi; đơn đã nhận hàng và lập hóa đơn có nhiều phụ thuộc, không thể “trở lại nháp” bằng một thao tác không ghi lịch sử. Trạng thái **Draft → Approved → Partially Executed → Fully Executed → Financially Posted → Closed** chỉ là mô hình khái niệm; doanh nghiệp phải ánh xạ đúng trạng thái của giải pháp ERP cụ thể.

### 3.2. Không làm mất chuỗi chứng từ gốc – điều chỉnh

Mọi nghiệp vụ sửa/hủy/trả cần liên kết tới chứng từ nguồn và chứng từ bị ảnh hưởng. Ví dụ một yêu cầu trả hàng phải truy về **đơn bán → phiếu giao → hóa đơn → lô/serial → chứng từ trả → credit note → hoàn tiền hoặc cấn trừ**. Nếu một mắt xích bị xử lý ngoài ERP, phải ghi cơ chế đối soát và đầu mối chịu trách nhiệm.

### 3.3. Sửa ở nguồn đúng, lan truyền có kiểm soát

Khi mã hàng sai do danh mục, cần sửa master data theo quyền rồi xác định chứng từ nào có thể được cập nhật hợp lệ. Khi lỗi do mapping tích hợp, phải kiểm tra lại các thông điệp đã xử lý và các chứng từ đích bị ảnh hưởng. **Sửa báo cáo để số khớp** mà không sửa nguồn phát sinh chỉ che sai lệch.

### 3.4. Phân tách nhiệm vụ và kiểm chứng độc lập

Người đề nghị sửa dữ liệu tài chính không mặc nhiên được tự duyệt và tự ghi sổ. Người xử lý trả hàng không được vừa thay số lượng đã nhận vừa xóa dấu QC. Các bước trọng yếu cần phân định **người yêu cầu – người kiểm tra – người phê duyệt – người thực hiện – người đối soát**; chức năng có thể kiêm nhiệm chỉ khi kiểm soát được phê duyệt cho phép.

### 3.5. Mỗi ngoại lệ phải có điểm đóng có thể đo lường

Đóng ngoại lệ không đồng nghĩa đóng ticket kỹ thuật. Định nghĩa “hoàn tất” phải bao gồm **trạng thái nghiệp vụ đúng, chứng từ đối ứng, dữ liệu kho và công nợ khớp, nhật ký đầy đủ, người chịu trách nhiệm xác nhận**. Khi một phần chưa hoàn tất, ghi tồn đọng có owner và hạn xử lý; không gán Completed cho toàn bộ ca.

## 4. Bản đồ trạng thái và cách xử lý phù hợp

### 4.1. Ma trận quyết định theo vòng đời chứng từ

| Tình trạng tại thời điểm phát hiện | Hướng xử lý thường cần xét | Các điều kiện phải kiểm tra |
| --- | --- | --- |
| **Nháp, chưa phê duyệt, chưa gửi** | Cho sửa trường hợp lệ hoặc hủy bản nháp | Không có tác động ngoài hệ thống, lưu lịch sử theo chính sách |
| **Đã phê duyệt, chưa thực hiện** | Yêu cầu thay đổi, hủy có phê duyệt hoặc tạo bản sửa đổi | Kiểm tra cam kết, giữ chỗ tồn, ngân sách, đơn đặt với bên ngoài |
| **Đã thực hiện một phần** | Đóng/hủy **phần chưa thực hiện**, trả lại phần đã thực hiện nếu hợp lệ, sửa bằng chứng từ đối ứng | Không xóa phần giao/nhận đã ghi; đối chiếu số còn mở |
| **Đã giao/nhận, chưa ghi hóa đơn** | Trả hàng hoặc điều chỉnh giao nhận theo quy trình có chứng cứ | Hàng đang ở đâu, QC, quyền sở hữu, kỳ và trạng thái kho |
| **Hóa đơn đã ghi nhận/phát hành** | Chứng từ điều chỉnh hoặc thủ tục hủy/điều chỉnh được phép; bút toán đảo khi hợp lệ | Quy định hóa đơn/thuế, quyền ký, AR/AP, kết nối hóa đơn điện tử |
| **Đã thanh toán/cấn trừ** | Điều chỉnh công nợ và xử lý hoàn tiền, bù trừ hoặc thu bổ sung | Tham chiếu ngân hàng, phí, ngày giá trị, đối soát số dư |
| **Đã khóa kỳ** | Xác định thủ tục điều chỉnh sau khóa hoặc bút toán kỳ phù hợp theo chính sách | Kiểm soát mở kỳ, cut-off, phê duyệt kế toán và ảnh hưởng báo cáo |
| **Đã đồng bộ sang hệ thống khác** | Điều chỉnh có sự kiện/bản tin đối ứng, đồng bộ lại có kiểm soát | Khóa chống trùng, thứ tự sự kiện, nguồn sự thật, xác nhận đích |

Không áp dụng ma trận như một luật máy móc. Cùng chữ “đã duyệt” ở hai phân hệ khác nhau có thể mang nghĩa khác; **trạng thái thực tế, chính sách và quy định pháp lý** quyết định phương thức hợp lệ. Nếu một giao dịch đã ghi nhận ở nhiều hệ thống, thay đổi thường cần **một chuỗi công việc phối hợp**, không phải thao tác đơn lẻ.

### 4.2. Cây quyết định cho người xử lý

~~~mermaid
flowchart TD
    A["Phát hiện ngoại lệ và tra cứu chứng từ gốc"] --> B{"Có dấu hiệu gian lận, sai lệch trọng yếu hoặc lộ dữ liệu?"}
    B -- "Có" --> C["Ngăn tác động tiếp diễn, bảo toàn chứng cứ, chuyển cấp theo quy chế"]
    B -- "Không" --> D["Xác định trạng thái, kỳ kế toán và các chứng từ phụ thuộc"]
    C --> D
    D --> E{"Chưa có tác động nghiệp vụ/kế toán và còn được sửa?"}
    E -- "Có" --> F["Sửa hoặc hủy có quyền, lý do và lịch sử"]
    E -- "Không" --> G{"Có hàng/dịch vụ cần trả hoặc đảo luồng thực hiện?"}
    G -- "Có" --> H["Lập yêu cầu trả/điều chỉnh giao nhận và đối ứng tài chính"]
    G -- "Không" --> I["Lập chứng từ điều chỉnh/đảo hoặc xử lý lỗi tích hợp hợp lệ"]
    F --> J["Chạy lại kiểm soát và đối soát"]
    H --> J
    I --> J
    J --> K{"Kho, công nợ, thuế và hệ thống liên quan đã khớp?"}
    K -- "Chưa" --> L["Giữ issue mở, xác định owner, xử lý tiếp"]
    L --> J
    K -- "Đã khớp" --> M["Xác nhận chuyên môn và đóng có bằng chứng"]
~~~

Đối với các ca bất thường nghiêm trọng, bước cô lập phải tuân thủ quy trình bảo mật, kiểm soát dữ liệu và duy trì hoạt động; không tự ngắt hệ thống sản xuất nếu người thực hiện không có thẩm quyền hoặc phương án an toàn.

## 5. Phân loại ngoại lệ theo nguồn phát sinh và tác động

| Nguồn phát sinh | Ví dụ | Rủi ro chính | Chủ sở hữu cần tham gia |
| --- | --- | --- | --- |
| **Người dùng/nhập liệu** | Sai số lượng PO, nhầm khách hàng, nhập sai điều kiện thanh toán | Tác động đến phê duyệt, nghĩa vụ và số liệu | Chủ quy trình, người phê duyệt, kế toán nếu đã ghi sổ |
| **Khách hàng/nhà cung cấp** | Trả hàng, thiếu hàng, đổi giá, chứng từ điều chỉnh | Lệch kho, công nợ, tranh chấp thương mại | Bán hàng/mua hàng, kho, QC, kế toán |
| **Danh mục dữ liệu** | Trùng mã đối tác, sai đơn vị tính, tài khoản kế toán chưa ánh xạ | Lỗi lặp trên nhiều chứng từ, đối chiếu sai | Chủ dữ liệu, quản trị ERP, nghiệp vụ |
| **Tích hợp** | Bản tin đến chậm, gửi hai lần, thứ tự sai, thiếu xác nhận | Giao dịch trùng hoặc bỏ sót, nguồn–đích lệch | IT/tích hợp, hệ thống nguồn/đích, nghiệp vụ |
| **Phân quyền** | Người bán tự vượt hạn mức, kho tự duyệt điều chỉnh lớn | Vượt quyền, thiếu SoD và audit trail | Chủ quy trình, IT, kiểm soát nội bộ |
| **Kỳ kế toán/thuế** | Hóa đơn sai kỳ, credit note tới sau khóa sổ | Sai báo cáo, sai nghĩa vụ theo quy định | Kế toán, thuế, người quản trị kỳ |
| **Hạ tầng/vận hành** | Mất kết nối khi đang ghi, job chạy lại sau timeout | Không biết chứng từ đã ghi hay chưa | Service desk, IT, đối tác, nghiệp vụ xác minh |

Mức độ ưu tiên cần căn cứ **ảnh hưởng đến tiền, tồn kho, khách hàng, tuân thủ và khả năng tiếp tục vận hành**, không chỉ số lượng ticket. Một lỗi chỉ ở một chứng từ nhưng ảnh hưởng số dư trọng yếu có thể nghiêm trọng hơn lỗi hiển thị ở hàng trăm màn hình.

## 6. Thiết kế luồng xử lý ngoại lệ dùng chung toàn doanh nghiệp

### 6.1. Các bước bắt buộc

1. **Phát hiện và ghi nhận:** người dùng hoặc cơ chế giám sát tạo mã case; lưu loại chứng từ, số tham chiếu, thời điểm, triệu chứng và mức ảnh hưởng.
2. **Bảo toàn trạng thái:** kiểm tra chứng từ nào đã ghi, ai sở hữu, quyền sửa, kỳ nào, bản tin tích hợp nào đã gửi; khóa/cô lập giao dịch nếu nguy cơ tiếp tục phát sinh và quy trình cho phép.
3. **Phân loại:** xử lý nghiệp vụ, trả hàng, sửa/hủy chứng từ, yêu cầu thay đổi, lỗi tích hợp, lỗi sản phẩm hay nghi vấn kiểm soát.
4. **Đánh giá tác động xuyên phân hệ:** kho, mua/bán, AR/AP, sổ cái, thuế, thanh toán, báo cáo và các hệ thống kết nối.
5. **Đề xuất phương án:** người sở hữu nghiệp vụ đưa ra cách xử lý, giá trị ảnh hưởng, phương án tạm nếu cần và kế hoạch kiểm chứng.
6. **Phê duyệt:** người có thẩm quyền ký theo ma trận quyết định; nếu vượt ngưỡng hoặc ảnh hưởng luật/chính sách, chuyển cấp đúng người.
7. **Thực hiện có kiểm soát:** tạo chứng từ điều chỉnh hoặc thao tác hợp lệ; không sửa trực tiếp DB sản xuất để “qua bước” nếu chưa được cấp thẩm quyền, kiểm soát và kế hoạch phù hợp.
8. **Kiểm tra hồi quy và đối soát:** xác nhận cả các hệ thống đã nhận tác động lẫn báo cáo tồn, công nợ, thuế; thử gửi lại nếu có tích hợp.
9. **Đóng hồ sơ:** lưu chứng từ nguồn–đích, bằng chứng, ngày giờ, owner, người phê duyệt và bài học/nguyên nhân gốc nếu lỗi lặp.

### 6.2. Trường thông tin tối thiểu của một case

| Trường | Ví dụ minh họa |
| --- | --- |
| Case ID | EX-ERP-024 |
| Loại | Customer Return / Invoice Correction / Cancellation / Integration Issue |
| Chứng từ gốc | SO-024, DN-024, INV-024 |
| Người phát hiện, lúc nào | Nhân viên bán hàng, ngày/giờ hệ thống và múi giờ |
| Quy tắc bị tác động | Khách được trả hàng trong điều kiện được phê duyệt |
| Mức ưu tiên và giá trị ảnh hưởng | P2 theo định nghĩa nội bộ; giá trị hàng/chứng từ cụ thể |
| Trạng thái và kỳ | Hóa đơn đã ghi, kỳ còn mở; hàng đã giao |
| Phương án và người phê duyệt | RMA, nhận kiểm tra QC, credit note; chủ quy trình và kế toán |
| Chứng từ tạo ra | RMA-024, GR-RT024, CN-024, chứng từ hoàn tiền nếu có |
| Đối soát và đóng | Số lượng kho, AR, báo cáo hóa đơn, chữ ký người kiểm |

**Không coi số liệu trong ví dụ này là dữ liệu thực tế doanh nghiệp**; các mã case và giá trị trong bài chỉ minh họa cách thiết kế.

## 7. Thiết kế quy trình trả hàng từ khách (Return-to-Seller)

### 7.1. Các bước và trách nhiệm

Với hàng đã bán và giao, quy trình nên dựa trên **yêu cầu trả hàng được chấp thuận (RMA – Return Merchandise Authorization)** hoặc hồ sơ tương đương:

| Bước | Hoạt động | Điều kiện quan trọng |
| --- | --- | --- |
| 1 | Khách đề nghị trả, nêu lý do, số lượng, ảnh/chứng cứ | Có đơn hàng, phiếu giao/hóa đơn tham chiếu; kiểm tra chính sách trả |
| 2 | Bán hàng/chăm sóc khách hàng kiểm tra quyền trả | Thời hạn, bảo hành, lý do, chủ sở hữu giao dịch, hàng đã trả trước đó |
| 3 | Người có thẩm quyền duyệt RMA | Không vượt lượng đã giao trừ trường hợp ngoại lệ được phê duyệt |
| 4 | Kho tiếp nhận vật lý, ghi lượng thực nhận và lô/serial | Có thể nhận thiếu so với RMA; không tự coi toàn bộ lượng yêu cầu đã nhận |
| 5 | QC phân loại hàng đủ điều kiện bán, sửa chữa, cách ly hoặc loại bỏ | Chỉ chuyển hàng đạt chuẩn vào tồn khả dụng theo chính sách |
| 6 | Kế toán xử lý chứng từ giảm phải thu/hoàn tiền hoặc điều chỉnh hóa đơn đúng quy định | Có chứng từ gốc, số tiền và thuế phù hợp; không tạo credit note trùng |
| 7 | Xử lý hàng và tiền ở luồng cuối | Có chứng từ nhập, bút toán hợp lệ, chứng từ ngân hàng/cấn trừ nếu phát sinh |
| 8 | Đối soát và đóng | Đối chiếu RMA – lượng nhận – QC – tín dụng khách – khoản hoàn tiền |

**RMA được phê duyệt không đồng nghĩa hàng đã về kho; phiếu nhập trả hàng không đồng nghĩa credit note đã phát hành; credit note không đồng nghĩa tiền đã hoàn.** Các trạng thái cần được quản lý riêng.

### 7.2. Ví dụ định lượng: khách trả một phần sau khi ghi nhận doanh thu

**Dữ liệu giả định độc lập, giá trị trước thuế:** công ty bán **40 chiếc** hàng SP-01, giá **200.000 đồng/chiếc**, lập hóa đơn giá trị **8.000.000 đồng**. Khách đã thanh toán **3.000.000 đồng**. Sau đó khách trả **5 chiếc**, đã được nhận và QC xác nhận đủ điều kiện bán lại. Chính sách cho phép giảm toàn bộ giá trị 5 chiếc bằng chứng từ điều chỉnh phù hợp; không có phí hay chiết khấu trong ví dụ.

| Đại lượng | Phép tính | Kết quả |
| --- | --- | ---: |
| Giá trị hóa đơn ban đầu | 40 × 200.000 | **8.000.000 đồng** |
| Giá trị được chấp thuận trả | 5 × 200.000 | **1.000.000 đồng** |
| Giá trị hóa đơn ròng sau điều chỉnh | 8.000.000 − 1.000.000 | **7.000.000 đồng** |
| Tiền khách đã thanh toán | Dữ kiện | **3.000.000 đồng** |
| Công nợ còn mở sau khi phân bổ đúng | 7.000.000 − 3.000.000 | **4.000.000 đồng** |
| Số lượng giao ròng | 40 − 5 | **35 chiếc** |

Nếu **giá vốn ban đầu** là **120.000 đồng/chiếc** (giả định bổ sung riêng cho ví dụ), 5 chiếc được nhập lại đủ điều kiện và kế toán xác nhận điều kiện ghi nhận, giá trị hàng nhập lại theo cùng cơ sở minh họa là **5 × 120.000 = 600.000 đồng**. Giá trị **600.000 đồng** liên quan tồn kho/giá vốn, **không phải** giá trị credit note **1.000.000 đồng** tính theo giá bán. Số tiền hạch toán cuối cùng phụ thuộc phương pháp giá vốn, kết quả QC, trạng thái hàng và chính sách được duyệt.

Nếu hàng trả **không đạt QC**, phải đưa vào khu vực cách ly và xử lý định giá/lỗ theo chính sách; không mặc nhiên tăng tồn hàng bán được 5 chiếc. Nếu khách đã trả đủ hóa đơn trước khi trả hàng, phần giá trị được chấp thuận giảm có thể trở thành **khoản phải hoàn hoặc số dư có để cấn trừ**, cần thêm quy trình thanh toán/đối soát, không tự giả định đã hoàn tiền.

### 7.3. Những ngoại lệ trong luồng trả khách cần test

- Khách xin trả **7 chiếc** nhưng chỉ gửi về **5 chiếc**; kho không được xác nhận nhận đủ 7.
- Khách trả cùng một dòng hóa đơn hai lần; tổng lượng đã chấp thuận trả không được vượt lượng hợp lệ.
- RMA gửi trùng qua API sau timeout; không sinh hai phiếu nhận hoặc hai credit note.
- Hàng đã trả thuộc lô/serial khác với hàng đã giao; cần xử lý theo chính sách và lý do có kiểm toán.
- Hàng trả trong khi hóa đơn đã được thanh toán hoặc kỳ sổ đã khóa.
- Một nhân viên bán hàng thử tự tạo, duyệt trả và ghi credit note vượt ngưỡng; cần kiểm soát SoD.

## 8. Trả hàng cho nhà cung cấp (Return-to-Vendor)

### 8.1. Phân biệt nhận vật lý và chấp nhận hàng

Một đợt giao có thể có **lượng đã đến**, **lượng đã được QC chấp nhận**, **lượng cách ly/trả**, và **lượng còn mở trên PO**. Nhập đủ kiện không có nghĩa toàn bộ được phép sử dụng hoặc phải thanh toán. Cần thiết kế quan hệ **PO → giao/nhận → QC → hóa đơn nhà cung cấp → debit/credit note hoặc chứng từ điều chỉnh → AP → thanh toán**, tùy hệ thống và quy định.

### 8.2. Ví dụ định lượng: nhận một phần có hàng bị từ chối

**Dữ kiện giả định độc lập:** PO đặt **100 chiếc** VT-02, giá **80.000 đồng/chiếc**, tổng giá trị đơn mua **8.000.000 đồng** trước thuế. Đợt đầu nhà cung cấp giao **60 chiếc**, QC chấp nhận **56 chiếc** và từ chối **4 chiếc**. Nhà cung cấp gửi hóa đơn cho **60 chiếc**.

| Thành phần | Công thức | Giá trị |
| --- | --- | ---: |
| PO ban đầu | 100 × 80.000 | **8.000.000 đồng** |
| Giá trị đợt giao 60 chiếc | 60 × 80.000 | **4.800.000 đồng** |
| Hàng chấp nhận 56 chiếc | 56 × 80.000 | **4.480.000 đồng** |
| Hàng từ chối 4 chiếc | 4 × 80.000 | **320.000 đồng** |
| Hàng chưa giao so với PO | 100 − 60 | **40 chiếc** |
| Hàng chưa được chấp nhận so với PO | 100 − 56 | **44 chiếc**, gồm 40 chưa giao và 4 bị từ chối |

**Kết quả thiết kế kỳ vọng:** hệ thống biểu diễn rõ 56 chiếc đạt, 4 chiếc cách ly/chờ trả và 40 chiếc chưa giao. Hóa đơn 4.800.000 đồng phải được đối chiếu với trạng thái nhận/QC theo **quy tắc đối chiếu ba bên** đã duyệt; phần **320.000 đồng** có thể cần giữ hoặc điều chỉnh hợp lệ. Không tự hạch toán công nợ ròng 4.480.000 đồng nếu chưa xét thời điểm, cơ chế ghi nhận và chứng từ hợp lệ của hai bên.

Nếu nhà cung cấp **giao bù 4 chiếc** thay vì giảm giá trị, hệ thống phải quản lý tương ứng phiếu trả, giao thay thế và hóa đơn; việc nhận hàng thay thế không được tự động tạo thêm một nghĩa vụ phải trả không hợp lệ. Kết thúc case cần đối chiếu cả **số lượng được chấp nhận** lẫn **hóa đơn/AP** và việc hoàn trả vật lý 4 chiếc bị lỗi.

### 8.3. Kiểm soát khi trả nhà cung cấp

Chủ quy trình mua hàng xác nhận thỏa thuận với nhà cung cấp; kho ghi nhận hàng rời khỏi đơn vị; QC xác nhận lý do; kế toán xác định cách điều chỉnh AP và hóa đơn phù hợp; IT/tích hợp kiểm tra sự kiện đã gửi cho hệ thống ngoài. **Không sửa giảm số lượng nhận ban đầu mà xóa mất lịch sử QC/trả hàng**.

## 9. Hủy đơn trước và sau khi thực hiện

### 9.1. Hủy đơn chưa giao/nhận

Với **đơn bán đã duyệt nhưng chưa xuất kho**, có thể cần hủy cam kết giao, giải phóng lượng tồn đã giữ, thu hồi lệnh soạn hàng và thông báo hệ thống bán hàng/khách. Với **đơn mua chưa nhận**, cần kiểm tra phê duyệt, cam kết với nhà cung cấp, số lượng đã đặt và các lệnh giao đang chờ. Điều kiện hủy và quyền hủy thuộc chính sách, không thể chỉ dựa vào trạng thái giao diện “Approved”.

**Ví dụ:** SO-CA01 đặt 20 chiếc, tồn khả dụng trước giữ chỗ là 25 chiếc. Khi đơn được giữ đủ 20, lượng khả dụng theo giả định là **5 chiếc**. Khách hủy toàn bộ trước khi kho xuất và chưa có giao dịch ngoài hệ thống; nếu việc hủy được duyệt và giải phóng giữ chỗ đúng một lần, khả dụng trở lại **25 chiếc**. Một sự kiện hủy bị gửi lại không được cộng thêm 20 lần thứ hai khiến tồn khả dụng lên 45.

### 9.2. Hủy phần chưa thực hiện

**Ví dụ độc lập:** PO 100 chiếc đã nhận hợp lệ 60, còn 40 chưa nhận. Do thay đổi nhu cầu, doanh nghiệp quyết định không mua nốt 40. Nếu chính sách cho phép, phần **chưa thực hiện** có thể bị đóng/hủy theo phê duyệt, nhưng **60 chiếc đã nhận và các hóa đơn liên quan vẫn tồn tại**, không thể xóa đơn gốc để biến giao dịch thành chưa từng xảy ra. Báo cáo phải thể hiện **đã nhận 60 – hủy phần còn lại 40**, khác với **đã nhận đủ 100** hoặc **hủy toàn bộ từ đầu**.

### 9.3. Đã giao hoặc đã ghi sổ: cần bù trừ nghiệp vụ phù hợp

Khi đơn đã giao, hủy đơn bán thường cần xử lý **hàng thực tế đã giao, hóa đơn, thuế và tiền khách**. Có thể phải thu hồi/trả hàng, xuất chứng từ điều chỉnh, đảo ghi nhận theo quy định, hoàn tiền hoặc cấn trừ. Tương tự, PO có hàng đã nhận và hóa đơn đã ghi cần luồng trả nhà cung cấp, điều chỉnh AP, xử lý thanh toán. Không sử dụng chức năng “Delete” hoặc “Cancel” làm đường tắt để bỏ qua chuỗi chứng từ.

## 10. Sửa chứng từ: được sửa trường gì ở giai đoạn nào?

### 10.1. Ma trận trường dữ liệu cần kiểm soát

| Trường cần sửa | Khi nháp | Sau phê duyệt | Sau giao/nhận hoặc ghi sổ |
| --- | --- | --- | --- |
| Ghi chú nội bộ không ảnh hưởng quyền/nghĩa vụ | Có thể cho phép theo vai trò | Có thể cho phép nếu lưu lịch sử | Có thể cho phép nếu không làm thay đổi chứng từ đã phát hành và có audit trail |
| Số lượng/đơn giá/hạn mức | Sửa trong quyền và quy tắc | Yêu cầu thay đổi, duyệt lại khi vượt ngưỡng | Điều chỉnh phần còn mở hoặc chứng từ đối ứng; kiểm tra kho, hóa đơn, AR/AP |
| Nhà cung cấp/khách hàng | Kiểm tra master và quyền | Thường cần kiểm soát phê duyệt và phụ thuộc | Có thể cần hủy/đảo giao dịch sai, tạo giao dịch đúng theo quy tắc |
| Mã hàng/đơn vị tính | Kiểm tra bảng mã và quy đổi | Kiểm soát tác động dự trữ, mua/bán | Cần xử lý chứng từ kho và giá trị; không chỉ đổi text |
| Mã thuế/kỳ kế toán/số hóa đơn | Tuân thủ quy tắc chứng từ và kỳ | Kiểm tra yêu cầu phát hành | Theo thủ tục hóa đơn/điều chỉnh và chính sách kế toán, có quyền riêng |
| Tài khoản ngân hàng đối tác | Kiểm chứng qua đầu mối đã đăng ký | Kiểm soát độc lập, lưu lịch sử | Không sửa âm thầm trên lệnh thanh toán đã duyệt/gửi |
| Mã tham chiếu tích hợp | Không tự sửa khóa kỹ thuật khi không có quyền | Phải giữ liên kết sự kiện | Ưu tiên sự kiện điều chỉnh và mapping phiên bản, chống giao dịch trùng |

Ma trận này là **khung thiết kế**, phải được cụ thể hóa theo dữ liệu và trạng thái trong ERP được chọn. Một trường tưởng như “chỉ là ghi chú” cũng có thể nằm trên hóa đơn phát hành hoặc báo cáo kiểm toán, khi đó quy tắc lưu lịch sử sẽ chặt hơn.

### 10.2. Quản lý phiên bản (amendment) và truy vết

Với tài liệu được phép sửa có kiểm soát, nên lưu **bản trước/bản sau, lý do, người đề nghị, người duyệt, thời gian, ảnh hưởng và mối liên hệ đến chứng từ đã phát sinh**. Hệ thống có thể triển khai qua versioning, change log hoặc đối tượng amendment; không được tự suy rằng mọi ERP hỗ trợ tự động cho mọi loại chứng từ.

**Ví dụ:** SO đã duyệt giá 120.000 đồng/chiếc, khách đồng ý đổi giá thành 125.000 trước khi giao. Quy trình To-Be phải ghi nhận **thay đổi 5.000 đồng/chiếc**, chữ ký người có thẩm quyền và tác động tới giữ chỗ, công nợ dự kiến, giao diện giá; nếu đơn đã xuất hóa đơn, chuyển sang quy trình điều chỉnh hóa đơn hợp lệ thay vì sửa mất giá cũ.

## 11. Đảo bút toán, chứng từ điều chỉnh và kỳ đã khóa

### 11.1. Sửa sai trước và sau khi ghi sổ

Trong một số tình huống, chứng từ nguồn bị sai nhưng chưa ghi sổ tài chính, việc sửa/hủy có thể còn trong phạm vi nghiệp vụ. Khi **đã ghi bút toán**, cần lựa chọn theo chuẩn mực và chính sách: **đảo bút toán có tham chiếu**, **bút toán điều chỉnh**, hoặc **chứng từ điều chỉnh hóa đơn**. Hệ thống phải bảo toàn số gốc và nội dung sửa, ngăn ghi trùng khi thao tác lại.

**Ví dụ hạch toán minh họa, không chỉ dẫn tài khoản chính thức:** một chi phí trước thuế bị ghi thừa **200.000 đồng**. Nếu được xác định sai, cách sửa phải có **bút toán/chứng từ hợp lệ** làm giảm tác động thừa 200.000 theo kỳ, tài khoản và quy tắc đã duyệt. Không xóa trực tiếp dòng ở bảng kế toán chỉ vì báo cáo tổng đang sai.

### 11.2. Kỳ kế toán đã khóa

Khi phát hiện lỗi thuộc kỳ đã khóa, cần xác định:

1. **Ngày nghiệp vụ, ngày hóa đơn, ngày hạch toán và kỳ báo cáo** theo chứng từ gốc.
2. Khoản sai thuộc loại nào và có trọng yếu theo chính sách hay yêu cầu pháp lý không.
3. Được phép thực hiện điều chỉnh vào kỳ hiện tại, mở lại kỳ hay cần thủ tục khác theo chính sách nào.
4. Ai có quyền đề nghị/duyệt thay đổi kỳ và ai ký báo cáo ảnh hưởng.
5. Chứng từ đối ứng đã lan sang thuế, công nợ, hợp nhất hoặc hệ thống ngoài chưa.

Một người dùng thông thường không được tùy ý đổi ngày chứng từ từ **30/06** sang **01/07** chỉ để hệ thống cho ghi. Việc sửa sai cần tuân thủ chính sách cut-off, kế toán và quy định áp dụng, đồng thời lưu **đường truy vết giải trình**.

### 11.3. Nghiệp vụ đảo không luôn triệt tiêu tất cả tác động

Đảo hóa đơn có thể làm thay đổi AR/AP nhưng hàng vẫn ở kho bên mua; đảo xuất kho có thể giải phóng tồn nhưng hóa đơn bên bán vẫn còn. **Mỗi phân hệ có đối tượng và tiêu chí hoàn tất riêng**. Phải có bảng “tác động – bước hoàn nguyên – người xác nhận” cho kho, công nợ, sổ cái, thuế, thanh toán và đối tác.

## 12. Đối chiếu xuyên phân hệ sau khi hủy, sửa hoặc trả

Một nghiệp vụ trả/hủy/sửa cần kiểm tra tối thiểu bốn lớp:

| Lớp đối chiếu | Kiểm gì? | Bằng chứng |
| --- | --- | --- |
| **Chứng từ và trạng thái** | Đơn gốc, chứng từ đối ứng, lý do, phần còn mở, trạng thái từng bước | ID nguồn–đích, lịch sử sửa và log quyết định |
| **Số lượng và vị trí hàng** | Giao/nhận ròng, hàng cách ly, hàng đủ điều kiện, lô/serial | Phiếu xuất–nhập, QC, báo cáo tồn |
| **Giá trị và sổ phụ** | AR/AP ròng, giá vốn/tồn, thuế, điều chỉnh, thanh toán | Hóa đơn/credit note, sổ công nợ và bút toán |
| **Hệ thống liên quan** | ERP, WMS, POS, CRM, cổng hóa đơn, ngân hàng, middleware | Mã thông điệp, log retry và báo cáo đối soát |

Ví dụ một case customer return không thể đóng nếu RMA và tồn kho đã xong nhưng credit note chưa được gửi đúng đến hệ thống lập hóa đơn, hoặc nếu credit note đã ghi mà yêu cầu hoàn tiền còn mở nhưng bị che khỏi báo cáo.

### 12.1. Quy tắc đối chiếu số ròng

Trong một phép tính **cùng tiền tệ, cùng kỳ, cùng phạm vi và cùng quy tắc thuế**, có thể định nghĩa:

\[
\text{Doanh thu ròng theo chứng từ minh họa} = \text{Doanh thu gốc} - \text{Giá trị giảm trừ hợp lệ}.
\]

\[
\text{Phải thu còn mở} = \text{Hóa đơn và điều chỉnh tăng hợp lệ} - \text{Giảm trừ hợp lệ} - \text{Tiền đã phân bổ hợp lệ}.
\]

Công thức phục vụ đối chiếu nghiệp vụ; cách phân loại tài khoản, thời điểm doanh thu và khoản thuế phải theo chính sách cụ thể. Không cộng các số tiền ở các tiền tệ khác nhau hoặc kỳ khác nhau mà không giải thích cơ sở quy đổi và cut-off.

### 12.2. Đối chiếu số lượng không chỉ dùng tồn cuối

Một ca trả hàng có thể khiến tổng tồn cuối **đúng** dù sai lô hoặc sai vị trí. Cần đối chiếu **mã hàng, đơn vị tính, lô/serial, kiện, vị trí, lượng khả dụng và trạng thái QC**, đặc biệt khi có WMS thuê ngoài hoặc kho quét nhiều lần cùng lệnh. Tổng đúng không chứng minh dữ liệu chi tiết đúng.

## 13. Tích hợp và chống ghi trùng khi có sự kiện điều chỉnh

### 13.1. Thiết kế hợp đồng dữ liệu của sự kiện

Một hệ thống ngoài ERP có thể gửi một sự kiện trả hàng, hủy đơn hoặc sửa hóa đơn qua API/message queue. Để xử lý an toàn, định nghĩa:

- **Event ID duy nhất**; **business key** gồm pháp nhân, loại chứng từ, mã nguồn, dòng và phiên bản khi cần.
- **Event type** rõ: Created, Approved, CancelRequested, Cancelled, Returned, CreditIssued, Reversed…; ý nghĩa không mâu thuẫn.
- **Trạng thái trước/sau** và quy tắc hợp lệ để chuyển; không nhận sự kiện “Cancelled” khi hàng đã giao mà chưa có nghiệp vụ đối ứng.
- **Tài liệu gốc và đối ứng:** reference đến PO/SO, GR/DN, invoice, credit note, payment.
- **Quy tắc idempotency:** gửi lại cùng sự kiện không tạo thêm chứng từ/ghi kho/công nợ.
- **Xử lý out-of-order:** credit note đến trước hóa đơn gốc, event hủy đến sau event giao, thông báo cập nhật đến trễ.
- **Cơ chế lỗi:** từ chối với lý do, retry, dead-letter queue nếu có, alert, người trực xử lý và đối soát nguồn–đích.
- **Bảo mật:** người/tài khoản gửi, xác thực, quyền tối thiểu, tránh lộ dữ liệu nhạy cảm trong log.

### 13.2. Ví dụ khi mạng trả timeout

Giả định WMS gửi sự kiện **RET-025** trả **5 chiếc** cho hóa đơn INV-025. ERP đã ghi nhận phiếu trả **GR-RET025**, nhưng WMS không nhận ACK và gửi lại **cùng RET-025**.

Kết quả đúng: **chỉ một** phiếu nhận trả có hiệu lực cho sự kiện này, tổng lượng trả vẫn là **5 chiếc** và không sinh thêm chứng từ giảm công nợ do retry. Log thể hiện sự kiện đã xử lý, có mã chứng từ đích, thời gian và trạng thái phản hồi. Nếu WMS gửi lại một **phiên bản mới** thay số lượng từ 5 thành 6, cần quy trình thay đổi/kiểm soát riêng, không vừa bỏ qua âm thầm vừa không tạo bút toán mới thiếu căn cứ.

### 13.3. Tránh phụ thuộc “thành công kỹ thuật”

HTTP 200, trạng thái “Delivered” hoặc “Job Completed” chỉ chứng minh một phần luồng kỹ thuật. Trước khi đóng, phải có bằng chứng **chứng từ nghiệp vụ đúng trạng thái, số lượng, giá trị và quyền** tại nơi nhận. Với sự kiện xuyên hệ thống có thể cần **outbox/inbox, hàng đợi bền vững hoặc cơ chế retry** theo kiến trúc thực tế; đối tác phải minh chứng giải pháp được chọn, không chỉ mô tả lý thuyết.

## 14. Phân quyền, ma trận trách nhiệm và thẩm quyền ngoại lệ

### 14.1. RACI mẫu cho quy trình trả khách và sửa hóa đơn

Quy ước: **A** chịu trách nhiệm cuối cùng cho một đầu ra; **R** thực hiện; **C** được tham vấn; **I** được thông báo. Các vai trò được viết gọn: **NV** = bộ phận bán hàng/chủ quy trình; **KHO** = kho và QC; **KT** = kế toán; **IT** = CNTT/tích hợp; **PD** = người/cấp phê duyệt ngoài chuyên môn theo quy chế (khi thay đổi vượt ngưỡng). Với chứng từ chuyên môn, chữ ký duyệt thực tế có thể cần người ở nhiều bộ phận; hãy **tách thành nhiều đầu ra có một A** khi áp dụng.

| Đầu ra | NV | KHO | KT | IT | PD |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xác nhận yêu cầu khách trả hợp chính sách | **A/R** | C | C | I | I |
| Xác nhận số lượng và QC hàng trả | C | **A/R** | I | I | I |
| Phê duyệt cách điều chỉnh hóa đơn/công nợ | C | C | **A/R** | I | I |
| Thiết lập và kiểm chứng tích hợp sự kiện trả | C | C | C | **A/R** | I |
| Phê duyệt ngoại lệ vượt ngưỡng đã ủy quyền | R | C | C | I | **A** |
| Đối soát công nợ sau credit note | C | I | **A/R** | C | I |
| Xác nhận đóng case nghiệp vụ sau đủ bằng chứng | **A** | R | R | C | I |

Ma trận không cấp quyền pháp lý mới. Chủ dự án và lãnh đạo nghiệp vụ phải phê duyệt **ngưỡng, ủy quyền, người thay thế và phương thức chứng minh**. Đối tác ERP thực hiện cấu hình, cung cấp log và khắc phục lỗi theo phạm vi nhưng không tự ký thay chủ quy trình/kế toán về kết quả nghiệp vụ.

### 14.2. Kiểm soát quyền cần thử

1. Nhân viên bán hàng có thể tự tạo, duyệt và thanh toán hoàn tiền vượt hạn mức không?
2. Người nhận trả có thể tự đổi QC từ “lỗi” thành “đạt” rồi lập phiếu nhập không?
3. Kế toán công nợ có thể sửa mã ngân hàng hoàn tiền và tự phê duyệt lệnh chi không?
4. Nhân sự mua hàng có thể thay đối tác hoặc tài khoản thanh toán trên PO đã duyệt không?
5. Người vận hành tích hợp có thể gửi lại một giao dịch tài chính theo cách tạo nhân đôi không?
6. Người dùng của công ty A có được thấy/sửa giao dịch thuộc công ty B ngoài quyền được cấp không?

Khi quy mô nhỏ cần kiêm nhiệm, thiết kế **kiểm soát bù trừ** có phê duyệt, log và người đối soát độc lập; không mặc nhiên mở vai trò quản trị viên cho tất cả.

## 15. Fit–gap và quyết định giải pháp khi thiết kế To-Be

Không phải nền tảng ERP nào cũng có cùng trạng thái, cách sửa hoặc loại chứng từ. Khi khảo sát giải pháp, cần chứng minh từng khả năng **theo phiên bản và cấu hình đã chọn**:

| Yêu cầu To-Be | Câu hỏi cần chứng minh | Cách đánh giá |
| --- | --- | --- |
| Hủy đơn chưa giao và giải phóng giữ chỗ | Có cho hủy có phê duyệt, không giải phóng hai lần khi retry? | Chạy demo/lab với số lượng trước/sau và log |
| Trả hàng một phần | Có RMA, QC, nhận một phần, giá trị credit note theo hàng thực nhận? | Chạy ca khách trả 5/40 và đối chiếu |
| Trả nhà cung cấp | Có phân biệt đã giao, đạt QC và hóa đơn chờ đối chiếu? | Thử PO 100, giao 60, QC nhận 56 |
| Điều chỉnh hóa đơn đã phát hành | Cơ chế theo quy định pháp lý và khả năng truy chứng từ? | Kế toán/thuế xác nhận trên môi trường và mẫu chứng từ |
| Sửa sau khóa kỳ | Chặn quyền, cho phép thủ tục hợp lệ và log? | Test trước/sau khóa, bằng chứng bút toán |
| Phân quyền ngoại lệ | Có ma trận duyệt, giới hạn số tiền, SoD và lịch sử? | Test tài khoản thường và tài khoản được ủy quyền |
| Sự kiện tích hợp hủy/return | Có idempotency, kiểm soát thứ tự, trả lỗi và đối soát? | SIT gửi trùng và gửi sai thứ tự |
| Theo dõi ngoại lệ xuyên hệ thống | Có case ID, liên kết SO/PO/GR/Invoice/Payment, trạng thái? | Demo luồng từ phát hiện đến đóng |

Kết quả phân loại **Fit chuẩn / Fit bằng cấu hình / Gap cần tùy biến / Gap cần tích hợp / Workaround / Chưa kiểm chứng** kèm bằng chứng, thời gian, chi phí và tác động nâng cấp. Đối tác phải nêu rõ phần mềm có thể làm **ngay trên phiên bản thử**, phần phải cấu hình và phần chỉ mới đề xuất. “Có thể viết code” không đồng nghĩa đã đạt nghiệp vụ.

## 16. Thiết kế SIT và UAT cho các nhánh ngoại lệ

### 16.1. Bộ ca kiểm thử tiêu biểu

| ID | Tình huống | Kết quả kỳ vọng và bằng chứng |
| --- | --- | --- |
| **EX-T01** | Sửa PO nháp, phê duyệt lại sau đổi giá | Trường đúng quyền, version/log, phê duyệt và giá trị mới |
| **EX-T02** | PO đã nhận 60/100, hủy phần còn mở 40 | 60 đã nhận giữ nguyên, 40 đóng đúng, không xóa GR và AP |
| **EX-T03** | Khách trả 5/40 chiếc đã giao và lập hóa đơn | RMA, nhận và QC 5, credit note 1.000.000, AR còn 4.000.000 khi đã thu 3.000.000 theo dữ kiện thử |
| **EX-T04** | Khách yêu cầu trả 7 nhưng kho thực nhận 5 | Không tự ghi nhận 7 vào tồn/credit note, phần chưa nhận vẫn mở hoặc xử lý theo quy chế |
| **EX-T05** | Trả nhà cung cấp: PO 100, giao 60, QC từ chối 4 | 56 chấp nhận, 4 cách ly/chờ trả, 40 chưa giao, 320.000 đồng sai lệch cần xử lý theo chính sách |
| **EX-T06** | Hủy đơn đã giữ 20, chưa xuất, retry cùng sự kiện | Chỉ giải phóng 20 đúng một lần, tồn khả dụng trở về mức đầu |
| **EX-T07** | Hóa đơn đã ghi nhưng nhập sai giá | Không sửa xóa chứng từ; tạo điều chỉnh/đảo hợp lệ, AR/AP và log đúng |
| **EX-T08** | Sửa chứng từ kỳ đã khóa | Người thường bị chặn; quy trình điều chỉnh có thẩm quyền và cut-off đúng |
| **EX-T09** | Người bán tự duyệt trả tiền vượt ngưỡng | Bị chặn hoặc chuyển duyệt, có audit trail |
| **EX-T10** | WMS gửi trùng RET-025 sau timeout | Chỉ một phiếu nhận trả, đúng 5 chiếc, không nhân đôi credit note |
| **EX-T11** | Credit note đến ERP trước hóa đơn gốc | Báo trạng thái chờ/lỗi có owner; xử lý lại đúng sau khi dữ liệu nguồn đầy đủ |
| **EX-T12** | Thanh toán đã phát sinh rồi hóa đơn bị điều chỉnh | Công nợ, tiền đã phân bổ và khoản hoàn/cấn trừ khớp, không gửi lệnh ngân hàng trùng |
| **EX-T13** | Giao dịch liên công ty A–B có trả hàng | Hai bên có chứng từ đối ứng, AR A khớp AP B cùng tiền tệ/kỳ và lý do chênh lệch nếu tạm thời khác |
| **EX-T14** | Báo cáo cutover có chứng từ nháp và ngoại lệ đang mở | Đúng trạng thái nguồn–đích, không chuyển trùng, có danh sách owner/hạn sau Go-live |

**Mỗi ca là một phép thử có trạng thái khởi tạo riêng**. Các ví dụ định lượng EX-T03 và EX-T05 độc lập, không cộng 40 chiếc SP-01 với 100 chiếc VT-02. Khi thử hủy trước xuất và trả sau xuất, phải reset hoặc dùng chứng từ khác; không tận dụng trạng thái bị ảnh hưởng bởi lần thử trước rồi kết luận pass.

### 16.2. Bằng chứng cần thu

Mỗi test case phải có **tiền điều kiện, vai trò, dữ liệu nhập, thời điểm, thao tác, trạng thái trước/sau, chứng từ ID, kỳ, log, bút toán, số liệu kho/AR/AP, người xác nhận và ảnh/bản xuất nếu được phép**. Kết quả không đạt phải ghi **số thực tế** và issue, không chép số kỳ vọng vào cột đã quan sát.

### 16.3. Các cổng chất lượng liên quan

- **Thiết kế To-Be:** chủ quy trình và kế toán ký quy tắc sửa, hủy, trả, ngoại lệ và ngưỡng quyết định.
- **SIT:** nhóm kỹ thuật và hệ thống liên quan chứng minh đồng bộ sự kiện, dữ liệu và xử lý lỗi.
- **UAT:** các phòng ban chạy luồng bình thường lẫn ngoại lệ, xác nhận kết quả nghiệp vụ và kiểm soát.
- **Go/No-Go:** người có thẩm quyền đánh giá lỗi trọng yếu còn mở, khả năng rollback, phân quyền, đối soát dữ liệu và hỗ trợ vận hành.
- **Hypercare/BAU:** có runbook, owner, nhật ký, chỉ số và người tiếp nhận cho ngoại lệ phát sinh thật.

## 17. Dữ liệu chuyển đổi, cutover và ngoại lệ lịch sử

Khi chuyển ERP, không phải mọi chứng từ cũ đều đã đóng. Có đơn mua nhận một phần, đơn bán đã giao chưa hóa đơn, hàng khách trả đang chờ QC, credit note chưa đối soát, hóa đơn bị tranh chấp và thanh toán chưa phân bổ. Nếu chỉ chuyển số dư tổng mà bỏ trạng thái và chứng từ gốc, hệ thống mới không biết **sửa hay trả từ đâu**.

### 17.1. Phân loại trước khi di chuyển

| Nhóm chứng từ nguồn | Quyết định cần thiết | Rủi ro khi chuyển thiếu |
| --- | --- | --- |
| Đơn nháp/chưa duyệt | Chuyển, đóng trước cutover hay tạo lại hợp lệ | Trùng yêu cầu hoặc sai quyền duyệt |
| Đơn đã duyệt còn mở | Chuyển phần đã thực hiện và phần còn mở | Giao/nhận hai lần, tồn giữ chỗ sai |
| Đơn đã giao nhưng chưa hóa đơn | Bảo toàn tham chiếu, nghĩa vụ và ngày thực tế | Mất doanh thu/công nợ hoặc ghi trùng kỳ |
| Return/RMA đang xử lý | Chuyển lượng được phép trả, đã nhận/QC, giá trị chờ điều chỉnh | Credit note sai số hoặc hàng trả không tìm được |
| Hóa đơn/credit note còn mở | Chuyển theo số và chi tiết đối ứng; có status | Không đối soát được AR/AP và thanh toán |
| Hàng lỗi/cách ly | Chuyển vị trí, trạng thái, lô/serial và giá trị theo quy tắc | Tự động đưa hàng lỗi vào tồn khả dụng |
| Lỗi tích hợp đang chờ retry | Chốt nguồn sự thật, event ID và trạng thái đã nhận | Gửi lại tạo chứng từ trùng sau Go-live |

### 17.2. Diễn tập cutover có một ca ngoại lệ đang mở

**Ví dụ giả định:** đến thời điểm đóng nguồn, RMA-OLD-015 đã được duyệt trả **8 chiếc**; kho cũ đã nhận **5 chiếc**, còn **3 chiếc** chưa về; kế toán chưa ghi credit note. Sau migration, hệ thống mới phải thể hiện **8 được duyệt, 5 đã nhận, 3 đang chờ**, trạng thái QC của 5 chiếc và nghĩa vụ điều chỉnh **chưa hoàn tất**, không tự nâng thành “đã trả 8/8 và giảm công nợ”.

Chạy kiểm thử tiếp nhận thêm 3 chiếc sau Go-live cần truy về RMA nguồn. Nếu hệ thống mới chỉ nạp 8 “đã trả” mà không giữ 5/3, kết quả số lượng có thể sai và khách có thể được giảm công nợ quá mức.

### 17.3. Đối soát và người ký sau chuyển đổi

Đối soát phải có ba tầng: **số bản ghi và trạng thái**, **số lượng/giá trị**, **quan hệ chứng từ nguồn–đích**. Chủ dữ liệu và chủ quy trình xác nhận, kế toán xác nhận các khoản ảnh hưởng sổ và công nợ, IT xác nhận kỹ thuật; đối tác cung cấp công cụ và báo cáo. Không lấy trạng thái “import thành công” làm bằng chứng mọi ngoại lệ được bảo toàn đúng.

## 18. Hồ sơ vận hành và chỉ số kiểm soát ngoại lệ

### 18.1. Bộ tài liệu tối thiểu

- **Process map To-Be:** luồng chuẩn và các nhánh trả, hủy, sửa, đảo, credit note, kỳ khóa, tích hợp lỗi.
- **Business rule catalog:** trạng thái, điều kiện, ngưỡng, dung sai, loại chứng từ, kỳ, quyền duyệt.
- **Exception matrix:** mã tình huống, người phát hiện, phân cấp, owner, hành động, hạn, điểm đóng.
- **RACI và SoD:** quyền tạo, xác minh, duyệt, thực hiện, đối soát; quy tắc khẩn cấp.
- **Mapping chứng từ:** ID nguồn–đích, loại chứng từ đối ứng, số lượng, tiền, trạng thái và nguồn sự thật.
- **SIT/UAT evidence:** test ID, dữ liệu, log, kết quả thực tế và chữ ký.
- **Runbook:** cách xử lý lỗi gửi trùng, hàng trả đến trước yêu cầu, hóa đơn sai kỳ, sửa bút toán, rollback theo quyền.
- **Danh sách tồn đọng:** ngoại lệ chưa đóng, người xử lý, SLA/OLA, biện pháp tạm và đầu ra còn thiếu.

### 18.2. KPI gợi ý

| Chỉ số | Cách đo | Điều kiện diễn giải |
| --- | --- | --- |
| Số ngoại lệ mở theo tuổi và mức độ | Case chưa đóng theo ngày phát hiện, đơn vị, phân hệ | Không reset tuổi khi chuyển ticket |
| Thời gian xử lý/khôi phục | Thời điểm kết thúc − thời điểm nhận trong lịch hỗ trợ đã định | Phân biệt phản hồi, khôi phục và đóng |
| Tỷ lệ xử lý đúng ngay lần đầu | Case không cần sửa lại sau kiểm chứng / case đã đóng hợp lệ | Cần tránh việc đóng sớm để đẹp chỉ số |
| Giá trị tồn/công nợ đang tranh chấp | Tổng theo tiền tệ, cặp đối ứng và kỳ | Không cộng nhiều đơn vị tiền tệ khi chưa quy đổi có căn cứ |
| Lỗi gửi trùng bị chặn | Số sự kiện trùng được phát hiện và không nhân đôi chứng từ | Cần biết có giao dịch trùng nào không phát hiện không |
| Chứng từ điều chỉnh không có tham chiếu | Số chứng từ thiếu liên kết nguồn / tổng chứng từ điều chỉnh | Có thể do loại nghiệp vụ hợp lệ; cần quy tắc phân loại |
| Tỷ lệ case quá hạn duyệt | Case chờ duyệt quá hạn / case cần duyệt | Phản ánh tắc ở luồng thẩm quyền |
| Tỷ lệ đối soát thành công | Case đóng có xác nhận đủ kho, AR/AP và hệ thống liên quan / case thuộc phạm vi | Chốt tiêu chí trước đo |

Chỉ số giúp chỉ ra điểm nghẽn, nhưng không được dùng **tỷ lệ ticket đóng** để che sai lệch tài chính trọng yếu hoặc lỗ hổng SoD còn mở.

## 19. Tình huống tổng hợp: sai giá, hàng trả và chứng từ đã chốt

### 19.1. Đề bài giả định

Doanh nghiệp bán hàng qua ERP, kho vận hành bằng WMS và hóa đơn phát hành qua một hệ thống kết nối. Đơn SO-EX09 bán **30 chiếc**, giá **150.000 đồng/chiếc** (trước thuế). Kho đã giao đủ, ERP ghi nhận hóa đơn **4.500.000 đồng**. Khách đã thanh toán **2.000.000 đồng**. Sau đó phát hiện **3 chiếc lỗi**, khách gửi yêu cầu trả. WMS gửi sự kiện nhận trả **RET-EX09** hai lần do timeout, trong khi kế toán vừa khóa kỳ phát hành hóa đơn.

**Yêu cầu phân tích:**

1. Hãy phân biệt hủy đơn, trả hàng, điều chỉnh hóa đơn và sự kiện gửi trùng trong tình huống.
2. Tính giá trị hàng đủ điều kiện giảm nếu cả 3 chiếc được chấp thuận trả theo giá bán; tính công nợ ròng sau điều chỉnh nếu hợp lệ.
3. Thiết kế các bước RMA, QC, ghi nhận kho và điều chỉnh tài chính, nêu ai phải phê duyệt.
4. Nêu cách ngăn RET-EX09 ghi hai phiếu nhập và hai chứng từ giảm công nợ.
5. Xác định rủi ro của kỳ đã khóa và những hồ sơ cần kiểm tra trước khi chỉnh số.
6. Liệt kê bằng chứng để đóng case và ít nhất hai ca SIT/UAT cần thực hiện.

### 19.2. Gợi ý tự đối chiếu

Không thể “hủy toàn bộ đơn như chưa từng giao” chỉ vì khách trả 3 chiếc; cần **RMA và xử lý trả hàng một phần**, kiểm soát chứng từ gốc đã ghi. Nếu ba chiếc được chấp thuận giảm đúng **150.000 đồng/chiếc**, giá trị giảm minh họa là **3 × 150.000 = 450.000 đồng**; giá trị bán ròng **4.500.000 − 450.000 = 4.050.000 đồng**. Khi khoản thu 2.000.000 đồng được phân bổ đúng và không có điều chỉnh khác, **công nợ còn mở = 2.050.000 đồng**. Các phép tính **trước thuế**, chưa xét cách xử lý hàng lỗi về giá vốn và thủ tục điều chỉnh hóa đơn theo quy định.

Người chăm sóc khách hàng và chủ quy trình xác nhận quyền trả; kho/QC xác nhận thực nhận và chất lượng 3 chiếc; kế toán/thuế xác định hình thức điều chỉnh hợp lệ khi kỳ đã khóa; IT kiểm soát idempotency bằng **RET-EX09** và truy vết giao diện. Case chỉ đóng khi số hàng thực tế, chứng từ điều chỉnh, AR, sự kiện tích hợp và hồ sơ phê duyệt đồng nhất. Các ca thử nên bao gồm **gửi trùng RET-EX09** và **điều chỉnh hóa đơn của kỳ đã khóa**, ngoài ca trả hàng một phần.

## 20. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ thiết kế luồng xử lý thành công | Người dùng tự giải quyết ngoại lệ ngoài ERP | Lập exception catalog trong fit–gap và test tình huống có lỗi |
| Cho xóa trực tiếp chứng từ đã ghi sổ | Mất dấu kiểm toán, AR/AP và báo cáo không giải thích được | Sử dụng đảo/điều chỉnh hợp lệ với tham chiếu gốc |
| Dùng một nút “Cancel” cho mọi trạng thái | Hủy nhầm cả phần đã giao/nhận | Ma trận quyết định theo trạng thái và phụ thuộc |
| Duyệt RMA thì coi hàng đã về | Tồn ảo, credit note vượt lượng thực nhận | Tách RMA, nhận, QC, điều chỉnh tiền |
| Cho hàng trả vào tồn khả dụng trước QC | Bán hàng lỗi, giá vốn và tồn sai | Giữ trạng thái cách ly, chỉ giải phóng khi đủ điều kiện |
| Sửa trực tiếp chứng từ kỳ đã khóa | Sai cut-off và hồ sơ thuế | Quy trình kế toán/thuế với người có thẩm quyền |
| Retry không có idempotency | Phiếu kho, công nợ, thanh toán trùng | Khóa nghiệp vụ/sự kiện và báo cáo đối soát |
| Người dùng tự yêu cầu, duyệt và thực hiện sửa tiền | Rủi ro gian lận và không phát hiện lỗi | Phân quyền SoD, kiểm soát bù trừ và log |
| Chốt ticket khi chỉ sửa màn hình | Dữ liệu ở WMS/CRM/AR/AP vẫn lệch | Xác nhận đầu ra xuyên hệ thống trước đóng |
| Chuyển ERP chỉ có số dư, bỏ các return đang mở | Không biết còn hàng/chứng từ nào phải xử lý | Migration theo trạng thái, số lượng và liên kết nguồn |
| Đánh dấu “Fit” vì nhà cung cấp chỉ trình chiếu | Đánh giá sai nỗ lực triển khai | Lab/demo với dữ liệu ngoại lệ, lưu chứng từ |

## 21. Checklist hoàn thiện thiết kế To-Be

- [ ] Có danh mục ngoại lệ cho mọi quy trình quan trọng; có sự kiện kích hoạt và người sở hữu.
- [ ] Phân biệt **trả lại, hủy, sửa, đảo và chứng từ điều chỉnh** theo từng loại chứng từ.
- [ ] Bản đồ trạng thái có quy tắc chuyển hợp lệ và ghi nhận phụ thuộc xuống kho, AR/AP, sổ cái và hệ thống ngoài.
- [ ] Có chính sách sửa trước/sau phê duyệt, sau ghi sổ, sau thanh toán và khi kỳ đã khóa.
- [ ] RMA, nhận hàng, QC, giảm công nợ và hoàn tiền/cấn trừ là các đầu ra riêng có thể đối soát.
- [ ] Return-to-vendor phân biệt đã giao, đã chấp nhận, hàng bị từ chối và hàng còn mở.
- [ ] Hủy phần chưa thực hiện không làm mất chứng từ đã giao/nhận.
- [ ] Phân quyền và SoD nêu rõ người yêu cầu, kiểm tra, duyệt, thực hiện và đối soát.
- [ ] Hợp đồng sự kiện tích hợp có khóa idempotency, retry, xử lý sự kiện sai thứ tự và log.
- [ ] Có dữ liệu và bước SIT/UAT cho cả ca bình thường, ca lỗi, ca trùng và ca kỳ đã khóa.
- [ ] Chứng từ đang mở trong migration giữ được trạng thái, nguồn gốc và số còn xử lý.
- [ ] Tiêu chí Go/No-Go nêu rõ ngoại lệ tài chính, kiểm soát và dữ liệu nào không được bỏ qua.
- [ ] Có runbook, đầu mối hỗ trợ, dashboard, danh sách tồn và điều kiện bàn giao BAU.
- [ ] Mỗi case đóng có bằng chứng **nghiệp vụ – kho – công nợ – tích hợp** phù hợp, được người có thẩm quyền xác nhận.

**Nguyên tắc ghi nhớ:** thiết kế quy trình đích ERP chỉ thực sự hoàn chỉnh khi hệ thống xử lý được cả lúc giao dịch diễn ra sai kỳ vọng. **Trả hàng** phải khớp hàng và tiền; **hủy** phải giữ được phần đã thực hiện; **sửa chứng từ** phải đúng trạng thái, quyền và kỳ; **đảo/điều chỉnh** phải có bằng chứng kế toán phù hợp. Mọi ngoại lệ cần một chủ sở hữu, một phương án hợp lệ, chuỗi chứng từ truy vết được và một kết quả cuối cùng có thể đối soát giữa các phòng ban.
