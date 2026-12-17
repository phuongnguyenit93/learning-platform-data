# Xây dựng yêu cầu RFI hoặc RFP từ nhu cầu và quy trình trọng yếu khi lựa chọn ERP

## 1. Tại sao RFI/RFP phải bắt đầu từ nghiệp vụ?

Trong dự án **ERP_IMPLEMENTATION**, lựa chọn giải pháp chỉ là bước khởi đầu của một hành trình từ khảo sát chênh lệch, thiết kế và triển khai đến tích hợp, phân quyền, chuyển đổi và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, go-live và hỗ trợ vận hành. Nếu hồ sơ mời nhà cung cấp chỉ liệt kê các tính năng như “có mua hàng”, “có bán hàng”, “có kế toán”, doanh nghiệp rất khó phân biệt giải pháp nào **thực sự vận hành được quy trình trọng yếu** của mình.

Một yêu cầu RFI/RFP tốt phải đi theo chuỗi truy vết:

**Mục tiêu kinh doanh → vấn đề hiện tại → quy trình end-to-end → kịch bản ngoại lệ và kiểm soát → yêu cầu có tiêu chí kiểm chứng → câu hỏi gửi nhà cung cấp → bằng chứng đánh giá.**

Ví dụ, “muốn tự động hóa mua hàng” chưa đủ để chọn ERP. Cần biết ai được tạo đơn, ai được duyệt, hàng nhận thiếu xử lý thế nào, hóa đơn lệch với đơn mua ra sao, quyền sửa tài khoản ngân hàng nhà cung cấp bị kiểm soát như thế nào, dữ liệu nào từ hệ thống cũ phải chuyển sang và giao dịch nào cần chạy xuyên hệ thống.

**Mục tiêu học tập:** sau bài này, bạn có thể lựa chọn giữa RFI và RFP, nhận diện quy trình trọng yếu, biến nhu cầu thành yêu cầu đo được, xây bộ câu hỏi và kịch bản demo có thể so sánh giữa nhà cung cấp, đồng thời kiểm soát phạm vi, giả định và dấu vết quyết định.

## 2. Phân biệt RFI, RFP và các bước liền kề

| Công cụ | Câu hỏi chính | Khi nào phù hợp | Đầu ra kỳ vọng |
|---|---|---|---|
| **RFI – Request for Information** (yêu cầu cung cấp thông tin) | Thị trường có những loại giải pháp/năng lực nào? Những phương án này đáp ứng bối cảnh của ta ở mức nào? | Chưa rõ giải pháp, mô hình triển khai, nhà cung cấp hoặc mức độ trưởng thành của thị trường. | Hồ sơ năng lực, mức phù hợp sơ bộ, khoảng trống cần khảo sát sâu và danh sách rút gọn. |
| **RFP – Request for Proposal** (yêu cầu đề xuất) | Anh/chị sẽ giải quyết những yêu cầu cụ thể này **bằng cách nào**, với phạm vi, lịch trình, đội ngũ, trách nhiệm, chi phí và bằng chứng gì? | Đã đủ rõ mục tiêu, phạm vi, tiêu chí đánh giá và cần đề xuất có thể so sánh. | Đề xuất giải pháp/triển khai, ma trận đáp ứng, demo/PoC, thương mại, rủi ro và cơ sở lựa chọn. |
| **RFQ – Request for Quotation** (yêu cầu báo giá) | Giá cho một cấu hình/sản phẩm/phạm vi đã xác định rõ là bao nhiêu? | Phạm vi và thông số mua sắm gần như đã cố định. | Báo giá theo đơn vị, điều kiện thương mại và thời hạn hiệu lực. |

**Không bắt buộc phải làm RFI rồi mới được làm RFP.** Doanh nghiệp có thể gửi RFP trực tiếp khi đã hiểu rõ thị trường và đủ căn cứ tạo hồ sơ mời thầu; cũng có thể dùng RFI để làm rõ các lựa chọn, sau đó chốt yêu cầu trước khi phát hành RFP.

RFI chủ yếu nhằm **khám phá và sàng lọc**; không nên mặc nhiên coi câu trả lời “có hỗ trợ” trong RFI là cam kết triển khai hoặc nghiệm thu. RFP cần đòi hỏi nhà cung cấp nêu **cách đáp ứng, phiên bản, giả định, cấu hình/tùy chỉnh, chi phí và cách chứng minh**. Giá trị ràng buộc của RFI/RFP, đề xuất và hợp đồng phụ thuộc quy chế mua sắm và điều khoản pháp lý áp dụng; cần nêu rõ trong tài liệu.

## 3. Chuẩn bị đầu vào trước khi viết yêu cầu

### 3.1. Bộ đầu vào tối thiểu

| Đầu vào | Nội dung cần thu thập | Người xác nhận thích hợp |
|---|---|---|
| **Mục tiêu và chỉ số kinh doanh** | Lý do thay ERP, lợi ích kỳ vọng, KPI hiện tại và mục tiêu, giới hạn đo lường. | Sponsor và chủ quy trình. |
| **Phạm vi tổ chức** | Pháp nhân, chi nhánh, nhà máy/kho, quốc gia, tiền tệ, ngôn ngữ, mô hình dịch vụ dùng chung. | Sponsor, tài chính, vận hành. |
| **Quy trình hiện tại (as-is)** | Lưu đồ, vai trò, khối lượng, điểm đau, hệ thống và thao tác thủ công, lỗi thường gặp. | Chủ quy trình và người dùng trực tiếp. |
| **Quy trình mục tiêu (to-be) ở mức định hướng** | Cần đạt kết quả nào, chuẩn hóa phần nào, những ngoại lệ nào bắt buộc. | Chủ quy trình, kiến trúc và kiểm soát. |
| **Dữ liệu** | Miền dữ liệu chủ, số dư, chứng từ mở, số lượng bản ghi, chất lượng, nguồn sở hữu, yêu cầu đối soát. | Data Owner, tài chính. |
| **Tích hợp** | Hệ thống nguồn/đích, tần suất trao đổi, sự kiện giao dịch, định danh, giám sát và xử lý lỗi. | IT, chủ ứng dụng và nghiệp vụ. |
| **Kiểm soát và tuân thủ** | Phân quyền, phê duyệt, SoD, dấu vết kiểm toán, yêu cầu bảo vệ dữ liệu và yêu cầu pháp lý thực tế. | Kiểm soát nội bộ, an ninh, pháp chế/thuế khi liên quan. |
| **Ràng buộc triển khai** | Mốc mong muốn, thời gian dừng cho phép, triển khai theo đợt, hỗ trợ chuyển đổi, đào tạo, ngân sách định hướng. | PMO, Sponsor, vận hành. |

Đánh dấu đầu vào là **đã xác nhận**, **giả định cần kiểm tra**, hoặc **chưa biết**. Không biến những ý kiến chưa thống nhất ở workshop thành yêu cầu “bắt buộc” một cách âm thầm.

### 3.2. Chọn quy trình trọng yếu theo rủi ro và giá trị

Không thể chỉ dựa vào số phòng ban tham gia hoặc số màn hình phần mềm. Một quy trình đáng đưa vào trọng tâm RFI/RFP khi sự cố của nó có thể gây ảnh hưởng lớn đến dòng tiền, báo cáo tài chính, vận hành, khách hàng, tuân thủ hoặc mốc go-live.

Các luồng ERP thường cần xem xét:

- **Procure-to-Pay (P2P):** nhu cầu mua → phê duyệt → đơn mua → nhận hàng/dịch vụ → hóa đơn → công nợ → thanh toán.
- **Order-to-Cash (O2C):** báo giá/đơn bán → kiểm tra hạn mức → giao hàng → hóa đơn → công nợ → thu tiền/đối soát.
- **Record-to-Report (R2R):** ghi sổ → đối chiếu các phân hệ → bút toán cuối kỳ → đóng kỳ → báo cáo quản trị/tài chính.
- **Plan-to-Produce** nếu có sản xuất: kế hoạch → nguyên vật liệu → lệnh sản xuất → chất lượng → nhập thành phẩm → giá thành.
- **Master data và kiểm soát xuyên hệ thống:** tạo nhà cung cấp/khách hàng, danh mục vật tư, tài khoản kế toán, phân quyền và nhật ký.

Có thể chấm sơ bộ mức quan trọng theo **tác động khi lỗi**, **tần suất/giá trị giao dịch**, **độ phức tạp liên phòng ban**, **phụ thuộc tích hợp/dữ liệu**, **yêu cầu tuân thủ**. Dùng thang 1–5 đã định nghĩa và thảo luận với chủ quy trình; điểm số chỉ hỗ trợ ưu tiên, không thay thế phán đoán về nghĩa vụ bắt buộc.

Với mỗi quy trình trọng yếu, cần có **một kịch bản chuẩn**, **ít nhất một ngoại lệ quan trọng**, **điểm kiểm soát**, **dữ liệu mẫu** và **kết quả mong đợi**. Đây là nền tảng để viết yêu cầu kiểm chứng được và yêu cầu nhà cung cấp thực hiện demo.

## 4. Quy trình chuyển nhu cầu thành yêu cầu kiểm chứng được

~~~mermaid
flowchart TD
    A["Mục tiêu kinh doanh và KPI"] --> B["Khảo sát hiện trạng, xác nhận đau điểm"]
    B --> C["Chọn quy trình E2E trọng yếu và ngoại lệ"]
    C --> D["Viết nhu cầu nghiệp vụ và yêu cầu kiểm soát"]
    D --> E["Tách thành yêu cầu nguyên tử, có độ ưu tiên"]
    E --> F["Định nghĩa bằng chứng và tiêu chí chấp nhận"]
    F --> G{"Đủ rõ để mời đề xuất chi tiết?"}
    G -->|Chưa| H["RFI: hỏi năng lực và phương án"]
    H --> B
    G -->|Rồi| I["RFP: ma trận đáp ứng, demo, dịch vụ, chi phí"]
    I --> J["Làm rõ công khai và đánh giá nhất quán"]
    J --> K["Lựa chọn có điều kiện và chốt phạm vi hợp đồng"]
~~~

### 4.1. Phân biệt nhu cầu, yêu cầu và giải pháp

**Nhu cầu:** “Giảm thời gian kiểm tra hóa đơn nhà cung cấp và hạn chế thanh toán sai.”

**Yêu cầu nghiệp vụ:** “Với hóa đơn tham chiếu đơn mua, hệ thống phải đối chiếu số lượng đã nhận, đơn giá và thông tin hóa đơn; những sai lệch vượt ngưỡng được cấu hình theo pháp nhân phải được đưa vào hàng đợi xử lý và chỉ được thanh toán khi có cấp phê duyệt phù hợp.”

**Tiêu chí kiểm chứng:** “Trong demo/UAT, thực hiện ba trường hợp: khớp hoàn toàn, nhận thiếu, đơn giá vượt dung sai. Chứng minh trạng thái chặn/thông qua, quyền duyệt và lịch sử xử lý cho từng trường hợp.”

**Phương án giải pháp:** “Dùng chức năng đối chiếu ba chiều có sẵn, cấu hình quy tắc và luồng duyệt” là một cách nhà cung cấp có thể đề xuất. Doanh nghiệp nên đặc tả **kết quả cần đạt** trước khi cố định một công nghệ hoặc màn hình cụ thể, trừ khi có ràng buộc đã được phê duyệt.

### 4.2. Công thức viết một yêu cầu tốt

Một yêu cầu có thể kiểm chứng thường bao gồm:

> **Trong điều kiện [bối cảnh/điểm kích hoạt]**, **[vai trò/hệ thống]** phải **[hành vi hoặc quy tắc]**, để **[kết quả]**, với **[giới hạn, ngoại lệ, phân quyền]**; cách xác nhận là **[kịch bản, dữ liệu và kỳ vọng]**.

Áp dụng các nguyên tắc:

1. **Một yêu cầu – một mục tiêu kiểm chứng:** tránh gộp “quản lý mua hàng, kho, thanh toán, báo cáo đầy đủ” vào một dòng.
2. **Có điều kiện và ngoại lệ:** thể hiện khi nào áp dụng, khác biệt theo pháp nhân và việc gì xảy ra khi dữ liệu thiếu hoặc giao dịch lỗi.
3. **Đo được:** nêu ngưỡng, đơn vị đo, dữ liệu mẫu và điều kiện thử khi đã được thống nhất. Không dùng riêng các từ “nhanh”, “tự động hoàn toàn”, “dễ sử dụng”, “bảo mật tốt”.
4. **Truy vết nguồn:** mã quy trình, người sở hữu, vấn đề đã xác nhận và tiêu chí kinh doanh.
5. **Trung lập giải pháp khi có thể:** không ghi tên sản phẩm hay cấu hình cụ thể nếu một phương án khác cũng giải quyết đúng nhu cầu.
6. **Có thể so sánh nhà cung cấp:** dùng cấu trúc phản hồi thống nhất, yêu cầu chỉ ra phần đáp ứng chuẩn, cấu hình, mở rộng hay bên thứ ba.

### 4.3. Hồ sơ một yêu cầu trong sổ đăng ký

| Thuộc tính | Ý nghĩa |
|---|---|
| **Requirement ID** | Mã duy nhất, ví dụ `P2P-F-001`, không đổi khi chỉnh thứ tự tài liệu. |
| **Process / Scenario ID** | Luồng end-to-end và tình huống liên quan, ví dụ `P2P-S03`. |
| **Business owner** | Người có trách nhiệm xác nhận ý nghĩa nghiệp vụ. |
| **Business rationale / KPI** | Vấn đề đang giải quyết và giá trị kỳ vọng. |
| **Requirement statement** | Hành vi hoặc ràng buộc cần đáp ứng. |
| **Priority / criticality** | Must / Should / Could cùng lý do và quy tắc chặn. |
| **Applicability** | Pháp nhân, đơn vị, phân hệ, quốc gia, vai trò hoặc giai đoạn áp dụng. |
| **Acceptance evidence** | Demo/PoC, tài liệu, test, báo cáo hoặc điều khoản cần chứng minh. |
| **Vendor response** | Cách đáp ứng, phiên bản, cấu hình/tùy chỉnh, phụ thuộc, hạn chế, chi phí. |
| **Traceability / status** | Liên kết đầu vào, thiết kế, kịch bản test; trạng thái đã duyệt/chưa rõ/đã thay đổi. |

Phải quản lý phiên bản của bộ yêu cầu. Sau khi chốt baseline phát hành RFP, mọi câu hỏi làm rõ ảnh hưởng nội dung đấu thầu cần được phân phối nhất quán đến các nhà cung cấp theo quy chế mua sắm.

## 5. Tình huống thực hành xuyên suốt: doanh nghiệp An Phú

**Toàn bộ dữ kiện trong tình huống dưới đây là giả định để học**, không phải thông số chuẩn cho mọi dự án.

Doanh nghiệp phân phối **An Phú** có **3 pháp nhân**, **2 kho**, khoảng **8.000 mã hàng** và xử lý **1.500 hóa đơn nhà cung cấp mỗi tháng**. Hiện các pháp nhân dùng hệ thống kế toán cũ và bảng tính rời; kho lưu dữ liệu tại một ứng dụng khác. Mục tiêu là triển khai ERP thống nhất quy trình mua hàng, kho, bán hàng và kế toán, dự kiến go-live **30/09/2027**.

Điểm đau được chủ quy trình xác nhận:

- Hóa đơn mua hàng bị đối chiếu thủ công giữa đơn mua, phiếu nhập và dữ liệu kế toán; phát hiện sai lệch chậm.
- Mã nhà cung cấp và tài khoản thanh toán không được quản lý thống nhất giữa các pháp nhân.
- Báo cáo tồn kho cập nhật không đồng bộ; bộ phận bán hàng có lúc xác nhận đơn dựa trên số tồn cũ.
- Trước đóng kỳ, kế toán mất thời gian đối chiếu công nợ và giao dịch đang mở.

**Nhóm điều hành đặt mục tiêu** giảm thao tác đối chiếu thủ công và nâng chất lượng số liệu. Các mục tiêu kinh doanh này cần có **đường cơ sở** và phương pháp đo trước khi chuyển thành KPI hợp đồng; nhà cung cấp không thể một mình bảo đảm kết quả nếu dữ liệu nguồn, tổ chức và người dùng chưa sẵn sàng.

### 5.1. Từ một vấn đề thành yêu cầu RFP

| Bước | Dữ liệu của An Phú |
|---|---|
| Nhu cầu | Giảm hóa đơn thanh toán sai hoặc bị xử lý chậm. |
| Quy trình | `P2P-01`: tạo đơn mua → nhận hàng tại kho → ghi hóa đơn → duyệt công nợ → thanh toán. |
| Điểm kiểm soát | Đối chiếu đơn mua–biên nhận–hóa đơn; tách người sửa thông tin thanh toán và người duyệt chi. |
| Ngoại lệ | Nhận thiếu hàng; hóa đơn đơn giá lệch; thay đổi tài khoản ngân hàng của nhà cung cấp. |
| Yêu cầu | `P2P-F-001`: hỗ trợ đối chiếu 3 chiều, cấu hình dung sai theo pháp nhân và chặn/đưa vào phê duyệt khi vượt dung sai. |
| Bằng chứng | Demo bằng ba bộ dữ liệu mẫu có kết quả kỳ vọng, chỉ ra audit trail và vai trò phê duyệt. |
| Câu hỏi RFP | “Đáp ứng bằng tính năng sẵn có hay tùy chỉnh? Nêu phiên bản, bước cấu hình, hạn chế, thời gian triển khai và chi phí.” |

Tương tự, yêu cầu **“đồng bộ tồn kho gần thời gian thực”** không đủ rõ. Cần thỏa thuận hệ thống nào là nguồn chân lý, sự kiện phát sinh khi nào, thời gian trễ tối đa, cơ chế phát lại thông điệp, chống ghi nhận trùng và tình huống mất kết nối. Những tham số chưa biết nên đánh dấu **TBD có chủ sở hữu** và lấy đề xuất phương án qua RFI hoặc vòng làm rõ RFP.

### 5.2. Bộ yêu cầu mẫu theo các miền ERP

Các ngưỡng trong bảng là **đề xuất giả định cho An Phú**, cần chủ sở hữu nghiệp vụ/CNTT phê duyệt trước khi phát hành RFP chính thức.

| ID / ưu tiên | Yêu cầu minh họa | Bằng chứng yêu cầu nhà cung cấp cung cấp |
|---|---|---|
| `P2P-F-001` / **Must** | ERP đối chiếu đơn mua, hàng nhận và hóa đơn; xử lý nhận thiếu và chênh lệch đơn giá theo quy tắc của từng pháp nhân. | Demo ba trường hợp, rule configuration, người phê duyệt ngoại lệ, dấu vết. |
| `O2C-F-001` / **Must** | Khi ghi nhận xuất kho cho đơn bán, dữ liệu phải được phản ánh nhất quán tới ghi nhận doanh thu/công nợ theo quy tắc tài chính đã duyệt. | Demo luồng đơn bán → giao hàng → hóa đơn → bút toán và tình huống hủy/đảo. |
| `R2R-F-001` / **Must** | Hệ thống hỗ trợ khóa kỳ và ngăn người không được cấp quyền ghi nhận vào kỳ đã khóa; ngoại lệ có nhật ký. | Demo khóa kỳ, phân quyền và thử bút toán vào kỳ đóng. |
| `MDM-D-001` / **Must** | Mã nhà cung cấp có chủ sở hữu, quy tắc phát hiện trùng và quy trình duyệt thay đổi thông tin ngân hàng. | Demo tạo trùng, duyệt sửa tài khoản và lịch sử trước/sau. |
| `MIG-D-001` / **Must** | Chuyển dữ liệu chủ, số dư và chứng từ mở theo bộ quy tắc ánh xạ đã duyệt; cung cấp báo cáo đối soát nguồn–đích và ngoại lệ. | Phương pháp migration, mẫu reconciliation, tiêu chí đối soát và trách nhiệm. |
| `INT-I-001` / **Must** | Tích hợp với ứng dụng kho xác định được giao dịch thành công/lỗi, có khả năng xử lý phát lại an toàn để tránh nhân đôi chứng từ. | Kiến trúc tích hợp, demo lỗi kết nối, retry/idempotency và giám sát. |
| `SEC-C-001` / **Must** | Quản lý quyền theo vai trò; ghi nhận ai tạo, sửa, phê duyệt các giao dịch nhạy cảm; hỗ trợ kiểm soát SoD. | Mẫu role matrix, SoD conflict, audit trail, cơ chế quản trị quyền. |
| `LOC-C-001` / **Must nếu áp dụng** | Đáp ứng các yêu cầu kế toán/thuế/hóa đơn điện tử áp dụng cho các pháp nhân trong phạm vi Việt Nam. | Bảng đối chiếu yêu cầu pháp lý cụ thể và phiên bản, cơ chế cập nhật; pháp chế/thuế xác nhận. |
| `NFR-P-001` / **Should** | Tại tải kiểm thử giả định **150 người dùng đồng thời**, thao tác tra cứu công nợ thông dụng đạt **p95 ≤ 3 giây** trong môi trường và dữ liệu thử đã thống nhất. | Phương pháp kiểm thử hiệu năng, điều kiện môi trường, kết quả theo percentile; nêu giới hạn. |
| `OPS-S-001` / **Must** | Nhà cung cấp/đối tác trình bày cơ chế giám sát, sao lưu, khôi phục, hỗ trợ sự cố, trách nhiệm trong hypercare và bàn giao vận hành. | RACI hỗ trợ, runbook, bằng chứng diễn tập, SLA đề xuất. |

**Phân biệt hai loại bằng chứng:** trong vòng chọn nhà cung cấp, demo, tài liệu kiến trúc, reference hoặc PoC giúp xác định *khả năng đáp ứng*; trong triển khai thực tế, doanh nghiệp vẫn phải lập test case và UAT/đối soát trên cấu hình, dữ liệu và hợp đồng đã thống nhất để quyết định *nghiệm thu*.

## 6. Phân loại và ưu tiên yêu cầu đúng cách

Một cách sử dụng **MoSCoW**:

| Mức | Ý nghĩa đối với hồ sơ mời đề xuất | Ví dụ |
|---|---|---|
| **Must** | Điều kiện thiết yếu cho phạm vi/tuân thủ/cổng chọn; nếu không đáp ứng cần xác định rõ loại trừ hoặc phương án khắc phục được chấp thuận trước khi lựa chọn. | Đối soát số dư tài chính; phân quyền duyệt thanh toán; chứng từ kế toán theo quy định áp dụng. |
| **Should** | Giá trị cao nhưng có thể chấp nhận phương án thay thế hoặc giai đoạn bổ sung; đánh giá chi phí–lợi ích rõ. | Bảng điều khiển phân tích nghiệp vụ tự phục vụ. |
| **Could** | Cải thiện trải nghiệm, ít ảnh hưởng quy trình lõi; đưa vào khi phù hợp chi phí và lịch. | Tùy chọn cá nhân hóa giao diện phụ trợ. |
| **Won't for this release** | Ngoài phạm vi đợt hiện tại, ghi nhận để tránh hiểu sai và phát sinh ngoài hợp đồng. | Triển khai lập kế hoạch sản xuất khi đợt 1 chỉ có phân phối. |

**Must** không có nghĩa “mọi chức năng đều phải có sẵn từ ngày ký hợp đồng”: trong RFP cần phân biệt khả năng sản phẩm sẵn có, cấu hình, phát triển bổ sung và giải pháp bên thứ ba, nhưng bất kỳ cách đáp ứng nào cũng phải có **phạm vi, chi phí, thời điểm và trách nhiệm nghiệm thu** rõ ràng. Với yêu cầu bắt buộc do luật hoặc kiểm soát trọng yếu, cần thiết kế **điều kiện loại (pass/fail gate)**, không chỉ cho điểm cao thấp.

Cách quyết định ưu tiên: dựa vào rủi ro khi không có, mức độ ảnh hưởng KPI, yêu cầu pháp lý/kiểm soát, phụ thuộc giữa các quy trình và tính bắt buộc khi go-live. PMO điều phối; **chủ quy trình và chủ kiểm soát tương ứng** xác nhận ưu tiên. Không để đối tác đang chào giải pháp tự quyết định điều gì là “không quan trọng”.

## 7. Xây dựng bộ RFI khi cần khảo sát thị trường

RFI nên đủ ngắn để nhà cung cấp trả lời trung thực và doanh nghiệp so sánh được, nhưng đủ bối cảnh để tránh tài liệu quảng cáo chung.

### 7.1. Cấu trúc RFI gợi ý

1. **Thư mời và mục tiêu khảo sát:** lý do tìm ERP, mục tiêu kinh doanh, yêu cầu bảo mật, đầu mối liên hệ, thời hạn trả lời.
2. **Hồ sơ doanh nghiệp (đã được phép chia sẻ):** ngành, số pháp nhân, quy trình và quy mô giao dịch theo khoảng, hệ thống chính, định hướng triển khai.
3. **Các vấn đề kinh doanh và quy trình trọng yếu:** mô tả 3–5 kịch bản E2E, ràng buộc đáng lưu ý.
4. **Câu hỏi giải pháp:** khả năng tiêu chuẩn, cấu hình, các sản phẩm bổ trợ, hỗ trợ nhiều pháp nhân, địa phương hóa.
5. **Câu hỏi kỹ thuật:** mô hình cloud/on-premise/hybrid, tích hợp, danh tính, audit, quản trị dữ liệu, khôi phục.
6. **Câu hỏi triển khai và vận hành:** kinh nghiệm ngành, đội ngũ, đối tác, phương pháp chuyển đổi dữ liệu, UAT, cutover, hypercare và hỗ trợ sau go-live.
7. **Thông tin thương mại sơ bộ:** mô hình tính phí, các cấu phần TCO, giả định thường gặp; chưa yêu cầu báo giá chi tiết khi phạm vi chưa rõ.
8. **Mẫu trả lời chuẩn:** để phân biệt năng lực đã phát hành, sản phẩm đang lên kế hoạch và dịch vụ cần mua thêm.

### 7.2. Các câu hỏi RFI cụ thể

| Mã | Câu hỏi gửi nhà cung cấp | Phản hồi mong đợi |
|---|---|---|
| `RFI-01` | Giải pháp hỗ trợ bao nhiêu pháp nhân và cách cô lập/chia sẻ dữ liệu kế toán, nhà cung cấp, khách hàng ra sao? | Kiến trúc tổng quan, giới hạn, ví dụ cấu hình nhiều pháp nhân. |
| `RFI-02` | Đối chiếu ba chiều mua hàng–nhập kho–hóa đơn được thực hiện bằng khả năng nào? | Tính năng sẵn có, phiên bản, cấu hình dung sai, ngoại lệ. |
| `RFI-03` | Sản phẩm và đối tác hỗ trợ kế toán/thuế/hóa đơn điện tử tại Việt Nam ở phạm vi nào? | Năng lực hiện tại, thành phần đối tác, giới hạn và chính sách cập nhật. |
| `RFI-04` | Có các mẫu tích hợp/API/event nào với WMS, ngân hàng hoặc hệ thống khác? | Tài liệu giao diện mẫu, phương án xử lý lỗi và bảo mật. |
| `RFI-05` | Phương pháp và công cụ migration, đối soát số dư và giao dịch mở được tổ chức thế nào? | Quy trình, checklist, mẫu chứng cứ từ dự án đã được phép công bố. |
| `RFI-06` | Những kiểm soát phân nhiệm, nhật ký phê duyệt và quản trị danh tính nào có sẵn? | Ví dụ role matrix và tài liệu security controls; hạn chế nếu có. |
| `RFI-07` | Ai thực hiện triển khai, có dự án ngành/phạm vi tương tự và đội ngũ địa phương không? | Kinh nghiệm, vai trò, mô hình hỗ trợ, tham chiếu có sự đồng ý. |
| `RFI-08` | Cấu phần chi phí nào thường phát sinh ngoài thuê bao/license? | Danh sách tích hợp, migration, tùy chỉnh, vận hành, nâng cấp, môi trường. |

Mẫu câu trả lời có thể dùng: **Có sẵn / Cấu hình / Cần mở rộng / Bên thứ ba / Chưa hỗ trợ / Cần làm rõ**, kèm **phiên bản, bằng chứng, hạn chế và giả định**. Với RFI, không nên biến mọi câu hỏi chưa trả lời thành lỗi loại nhà cung cấp; mục tiêu là tìm ra khoảng trống và quyết định có mời RFP hay không.

**Đầu ra RFI:** danh sách năng lực đã xác minh sơ bộ, các câu hỏi tồn đọng và những lựa chọn đáng đưa vào RFP/PoC. Ghi rõ nguồn, ngày nhận và độ tin cậy của từng khẳng định.

## 8. Xây dựng RFP có thể đưa đến đề xuất so sánh được

RFP cần giúp cả bên mua lẫn bên bán hiểu **phạm vi kết quả, cách kiểm chứng, việc ai làm và trách nhiệm thương mại**. Một RFP hiệu quả thường có các phần sau.

### 8.1. Mục lục RFP thực hành

| Phần | Nội dung cốt lõi |
|---|---|
| **A. Giới thiệu và quy chế tham gia** | Mục tiêu dự án, liên hệ chính thức, lịch RFP, cách gửi câu hỏi, quy tắc bảo mật, hiệu lực đề xuất và quyền sử dụng thông tin theo quy chế mua sắm. |
| **B. Phạm vi triển khai** | Pháp nhân, địa điểm, phân hệ, người dùng, đợt triển khai, tích hợp, dữ liệu và hạng mục loại trừ. |
| **C. Hiện trạng và mục tiêu** | Tóm tắt as-is/to-be, KPI, khối lượng, hệ thống liên quan, phụ thuộc và giả định rõ ràng. |
| **D. Danh mục yêu cầu** | Ma trận có ID, mức ưu tiên, phạm vi áp dụng, tiêu chí bằng chứng và mẫu phản hồi bắt buộc. |
| **E. Kịch bản demo/PoC** | Luồng chuẩn, ngoại lệ, dữ liệu mẫu ẩn danh, kết quả kỳ vọng, phương pháp ghi điểm chung. |
| **F. Giải pháp và kiến trúc** | Mô hình triển khai, phần mềm/phiên bản, tích hợp, dữ liệu, an ninh, khả năng mở rộng, giới hạn. |
| **G. Phương pháp triển khai** | Fit-gap, thiết kế, cấu hình, phát triển, chuyển đổi dữ liệu, SIT/UAT, đào tạo, cutover, hypercare, bàn giao. |
| **H. Nhân sự và quản trị** | RACI, vai trò phía khách hàng/nhà cung cấp, nhân sự chủ chốt, quy trình kiểm soát thay đổi và leo thang. |
| **I. Nghiệm thu và dịch vụ** | Deliverable, tiêu chí chấp nhận, bảo hành, SLA hỗ trợ, quản lý sự cố, thoát/chuyển giao nhà cung cấp. |
| **J. Báo giá và điều kiện thương mại** | Cấu trúc license/thuê bao, dịch vụ, chi phí phát sinh, đơn giá CR, dự phòng, giả định, thanh toán. |
| **K. Cách đánh giá và phụ lục** | Tiêu chí loại, trọng số, phương pháp chấm, hồ sơ pháp lý, câu trả lời mẫu và danh sách làm rõ. |

### 8.2. Mẫu trả lời bắt buộc cho từng yêu cầu

Nhà cung cấp phải trả lời theo một cấu trúc nhất quán để tránh câu trả lời “Yes – supported” không kiểm chứng được:

| Cột | Hướng dẫn trả lời |
|---|---|
| Requirement ID | Giữ nguyên ID của RFP để truy vết. |
| Mức đáp ứng | **Native / Config / Extension / Third-party / Not supported**; giải thích nếu kết hợp nhiều cách. |
| Chi tiết và phiên bản | Tính năng, phiên bản/phân hệ, đường đi nghiệp vụ, giới hạn, điều kiện cấp phép. |
| Cấu hình hoặc phát triển | Phần việc, công sức, phụ thuộc và ảnh hưởng nâng cấp/bảo trì. |
| Bằng chứng | Tài liệu sản phẩm, ảnh minh họa, demo/PoC, khách hàng tham chiếu khi được phép. |
| Chi phí và tiến độ | Đã bao gồm trong giá hay thêm phí; mốc sẵn sàng cho SIT/UAT và go-live. |
| Giả định và ngoại lệ | Việc khách hàng phải làm, dữ liệu đầu vào, hạn chế, thay đổi phạm vi. |
| Người chịu trách nhiệm | Hãng phần mềm, đối tác triển khai hay nhà cung cấp thứ ba; cách phối hợp khi sự cố. |

**Không nên cộng phần chức năng “sẽ có trong roadmap” vào năng lực hiện tại** nếu chưa có cam kết và căn cứ về ngày phát hành, bản quyền, phương án dự phòng. Yêu cầu nào chỉ hỗ trợ bằng tùy chỉnh phải được đánh giá thêm chi phí sở hữu, khả năng cập nhật phiên bản và kiểm thử hồi quy.

### 8.3. Mẫu kịch bản demo có thể chấm điểm

**Kịch bản `DEMO-P2P-01`: nhận thiếu hàng và hóa đơn vượt dung sai** (An Phú).

**Dữ liệu đầu vào giả định:** đơn mua `PO-AP-001` mua **100 đơn vị** hàng A, giá **200.000 VND/đơn vị**; kho thực nhận **90 đơn vị**; nhà cung cấp gửi hóa đơn **100 đơn vị**, đơn giá **210.000 VND/đơn vị**. Quy tắc thử là chỉ ghi nhận phần hợp lệ và **chặn thanh toán khi lượng hóa đơn vượt lượng nhận hoặc đơn giá vượt ngưỡng 0%**. Ngưỡng 0% phục vụ bài demo, không phải chính sách áp dụng chung.

**Bài trình diễn yêu cầu nhà cung cấp thực hiện:**

1. Tạo hoặc tải đơn mua và nhận hàng 90 đơn vị; quan sát số lượng mở còn 10.
2. Nhập hóa đơn 100 đơn vị với giá 210.000 VND; chỉ ra hệ thống phát hiện **cả chênh lệch số lượng và đơn giá**.
3. Thực hiện luồng xử lý ngoại lệ đúng vai trò; người không có quyền không thể tự ý bỏ chặn.
4. Trình bày nhật ký sửa đổi, người xử lý, trạng thái thanh toán; thực hiện phương án sửa/hủy/đảo chứng từ theo khả năng hệ thống.
5. Nêu phần nào là cấu hình chuẩn, phần nào phải phát triển mới; chi phí và ảnh hưởng tích hợp/kế toán.

**Đầu ra kỳ vọng:** nhà cung cấp chứng minh được hành vi kiểm soát trên dữ liệu mẫu, kể cả ngoại lệ. Nếu giải pháp chỉ xuất một báo cáo chênh lệch nhưng không ngăn được đường thanh toán đã nêu, hãy ghi nhận là **đáp ứng một phần hoặc chưa đáp ứng** theo rubric; không tự nâng thành đáp ứng đủ.

**Công bằng trong demo:** phát cùng dữ liệu, thời lượng, hướng dẫn và tiêu chí trước buổi demo; đặt câu hỏi làm rõ theo kênh chính thức; lưu log, bản ghi hoặc phiếu đánh giá theo quy định về bảo mật và đồng ý ghi hình. Không cho nhà cung cấp A nhận kịch bản dễ hơn nhà cung cấp B.

### 8.4. Yêu cầu nhà cung cấp đề xuất phạm vi triển khai, không chỉ sản phẩm

Trong ERP, phần mềm có tính năng nhưng dự án vẫn có thể thất bại nếu chưa rõ ai chịu trách nhiệm về:

- Thiết kế quy trình tương lai, cấu hình chuẩn, gap và các tùy chỉnh được chấp thuận.
- Thiết kế, xây dựng, kiểm thử, giám sát và xử lý lỗi tích hợp giữa ERP với WMS, ngân hàng, hóa đơn điện tử hoặc hệ thống khác.
- Làm sạch dữ liệu, mapping, chuyển đổi nhiều lần, đối soát số dư đầu kỳ và chứng từ mở; phân vai chủ dữ liệu phía doanh nghiệp và dịch vụ hỗ trợ phía đối tác.
- Ma trận phân quyền, kiểm tra xung đột SoD, audit trail và cấp quyền trước vận hành.
- SIT, UAT liên phòng ban, kiểm thử phi chức năng, bằng chứng và cơ chế xử lý lỗi.
- Kế hoạch cutover, diễn tập, phương án rollback, đào tạo, hỗ trợ go-live/hypercare, tài liệu và chuyển giao.

Yêu cầu đối tác trả **phạm vi bao gồm / không bao gồm**, deliverable, điều kiện khách hàng phải cung cấp, chủ sở hữu (RACI), phụ thuộc, lịch dự kiến và **điểm nghiệm thu** cho từng dòng công việc. Khi thương thảo, chuyển những cam kết quan trọng từ đề xuất vào SOW/hợp đồng với thứ tự ưu tiên tài liệu và cơ chế xử lý thay đổi rõ.

## 9. Phương pháp đánh giá RFI/RFP, không lệ thuộc lời quảng cáo

### 9.1. Kiểm tra điều kiện bắt buộc trước khi chấm điểm

Ví dụ điều kiện sơ tuyển/phù hợp trọng yếu:

- Đáp ứng yêu cầu pháp lý, bảo vệ dữ liệu và kiểm soát mà doanh nghiệp xác nhận là bắt buộc.
- Có phương án khả thi cho dữ liệu tài chính, quy trình P2P/O2C trọng yếu và các tích hợp đã xác định.
- Đáp ứng các điều kiện tối thiểu về hỗ trợ, quyền sử dụng và trách nhiệm triển khai theo chính sách mua sắm.

Điều kiện **pass/fail** phải định nghĩa trước, minh bạch, áp dụng như nhau cho các bên và được ghi trong RFP. Nếu nhà cung cấp không đạt một điều kiện chặn, điểm tổng cao không tự hợp thức hóa lựa chọn. Với yêu cầu còn chưa rõ, cần chính thức làm rõ thay vì suy đoán mức đạt.

### 9.2. Ma trận điểm có trọng số minh họa

Trọng số dưới đây là **ví dụ cho An Phú**, không phải chuẩn cố định:

| Nhóm tiêu chí | Trọng số | Bằng chứng cần quan sát |
|---|---:|---|
| Quy trình và tính năng trọng yếu | 30% | Demo P2P/O2C/R2R, ngoại lệ và kết quả kiểm thử mẫu. |
| Tích hợp và dữ liệu | 20% | Kiến trúc tích hợp, công cụ migration, đối soát, xử lý lỗi. |
| Kiểm soát, bảo mật và yêu cầu địa phương | 15% | Role/SoD, audit, tuân thủ được đối chiếu với quy định áp dụng. |
| Năng lực và cách triển khai | 15% | Đội ngũ, phương pháp, kế hoạch, tham chiếu phù hợp và RACI. |
| Tổng chi phí sở hữu | 10% | Chi phí so sánh cùng giả định, quyền sử dụng và chi phí mở rộng. |
| Vận hành và hỗ trợ | 10% | SLA, hypercare, bàn giao, nâng cấp, thoát dịch vụ. |
| **Tổng** | **100%** | |

Với mỗi nhóm, quy định rubric **0–5** từ trước: **0** = không có bằng chứng/không đáp ứng; **1** = đáp ứng rất hạn chế; **2** = một phần đáng kể còn thiếu; **3** = đáp ứng cơ bản với điều kiện hợp lý; **4** = đáp ứng tốt, có bằng chứng; **5** = đáp ứng đầy đủ, rõ ngoại lệ và đã chứng minh theo kịch bản. Điểm phải bám vào **bằng chứng cụ thể**; khi hội đồng bất đồng, lưu nhận xét và lý do.

**Công thức:** điểm quy đổi của một nhóm = *(điểm 0–5 / 5) × trọng số nhóm*. Điểm toàn bộ là tổng các nhóm, tối đa 100.

Giả sử hai bên đã vượt các điều kiện bắt buộc:

| Nhóm (trọng số) | Nhà cung cấp X (0–5) | Điểm quy đổi X | Nhà cung cấp Y (0–5) | Điểm quy đổi Y |
|---|---:|---:|---:|---:|
| Chức năng (30) | 4 | 24 | 5 | 30 |
| Tích hợp và dữ liệu (20) | 4 | 16 | 3 | 12 |
| Kiểm soát và địa phương (15) | 5 | 15 | 3 | 9 |
| Triển khai (15) | 3 | 9 | 5 | 15 |
| Chi phí (10) | 3 | 6 | 4 | 8 |
| Vận hành (10) | 4 | 8 | 3 | 6 |
| **Tổng** | | **78/100** | | **80/100** |

Kết quả giả định này cho thấy **Y cao hơn 2 điểm**, nhưng chỉ là đầu vào quyết định. Hội đồng phải kiểm tra độ tin cậy của demo, chi phí chưa bao gồm, rủi ro triển khai, phụ thuộc bên thứ ba và độ nhạy với trọng số. Nếu Y không đạt một điều kiện Must có tính chặn (ví dụ không thể đáp ứng kiểm soát thanh toán theo quy định), thì **80 điểm không có nghĩa Y được chọn**.

### 9.3. Tổng chi phí sở hữu (TCO) để tránh so giá không cùng phạm vi

So sánh theo cùng kỳ giả định, thường **3–5 năm** do doanh nghiệp chọn, và nêu rõ cơ sở quy đổi tiền tệ/thuế, tăng trưởng người dùng và khối lượng. Các cấu phần cần hỏi gồm:

| Nhóm chi phí | Ví dụ câu hỏi RFP |
|---|---|
| Bản quyền/thuê bao | Tính theo user, loại user, phân hệ, pháp nhân, giao dịch, kho hoặc dung lượng? Giá tăng thế nào? |
| Môi trường và hạ tầng | Có bao gồm dev/test/UAT/production, sao lưu, logging, lưu trữ và DR? |
| Triển khai | Phạm vi cấu hình, thiết kế, nhân lực, quản lý dự án, onsite/remote, đào tạo? |
| Dữ liệu và tích hợp | Bao nhiêu đợt chạy migration, bao nhiêu interface, ai trả phí API và bên thứ ba? |
| Tùy chỉnh và nâng cấp | Công sửa đổi và kiểm thử hồi quy; tùy chỉnh có được duy trì khi nâng phiên bản không? |
| Vận hành và hỗ trợ | Hypercare bao lâu; SLA sau đó; thời gian phản hồi và khắc phục; chi phí ngoài giờ? |
| Thay đổi và thoát dịch vụ | Đơn giá CR, quyền xuất dữ liệu, định dạng xuất, hỗ trợ chuyển đổi nhà cung cấp, phí kết thúc? |

Yêu cầu nhà cung cấp tách **giá cố định, giá theo khối lượng, giá ước tính, khoản chưa gồm**. So sánh “license rẻ hơn” không đủ nếu một bên tính riêng giao diện WMS, migration hoặc hỗ trợ sau go-live.

## 10. Kiểm soát chất lượng và truy vết suốt quá trình chọn giải pháp

### 10.1. Ma trận truy vết từ nhu cầu tới hợp đồng/UAT

| Business need | Quy trình/kịch bản | Requirement ID | Nhà cung cấp và bằng chứng | Sau lựa chọn |
|---|---|---|---|---|
| Chặn thanh toán hóa đơn sai | `P2P-01` / `DEMO-P2P-01` | `P2P-F-001` | Demo, phiên bản, trạng thái Native/Config/Extension | Fit-gap → cấu hình → SIT/UAT → biên bản chấp nhận. |
| Kiểm soát sửa tài khoản NCC | `MDM-02` | `MDM-D-001`, `SEC-C-001` | Role/SoD matrix, demo audit log | Thiết kế role → kiểm thử quyền → UAT/kiểm soát. |
| Đối soát số dư đầu kỳ | `R2R-03` | `MIG-D-001` | Kế hoạch migration, mẫu bảng đối soát | Mapping → rehearsal → đối soát nguồn–đích → ký xác nhận. |
| Ngăn chứng từ tích hợp bị trùng | `INT-04` | `INT-I-001` | Kiến trúc, demo retry, log giám sát | Thiết kế API → SIT lỗi mạng → cutover → vận hành. |

Không cần yêu cầu chi tiết hóa mọi bước triển khai trong giai đoạn RFI, nhưng **đủ đường truy vết** để khi nhà cung cấp được chọn, từng lời hứa có thể được chuyển thành công việc, tiêu chí kiểm thử và nghĩa vụ hợp đồng.

### 10.2. Ai làm gì và phê duyệt ở đâu?

| Vai trò | Trách nhiệm trọng tâm |
|---|---|
| **Sponsor / Ban chỉ đạo** | Xác nhận mục tiêu, giới hạn ngân sách, tiêu chí quyết định, điều kiện bắt buộc và cấp phê duyệt lựa chọn theo điều lệ. |
| **Procurement / Legal** | Quy trình mời thầu, công bằng nhà cung cấp, bảo mật, điều khoản dự thảo, ghi nhận và phân phối câu hỏi làm rõ. |
| **PMO / BA** | Tổ chức workshop, quản lý version/ID, tổng hợp yêu cầu, ma trận truy vết, hồ sơ và biên bản đánh giá. |
| **Chủ quy trình** | Xác nhận nhu cầu, quy trình ngoại lệ, ưu tiên, kịch bản demo và chấm phần nghiệp vụ. |
| **Data Owner / Finance** | Xác nhận dữ liệu, đối soát, quy tắc kế toán/báo cáo và rủi ro tài chính. |
| **IT / Architecture / Security** | Đánh giá tích hợp, kiến trúc, phi chức năng, bảo mật, SoD, vận hành và phụ thuộc công nghệ. |
| **Đối tác/nhà cung cấp** | Trả lời nhất quán, khai báo giả định/hạn chế/phụ thuộc và chứng minh năng lực theo cùng kịch bản. |

Một lịch minh họa gồm: **tuần 1–2** khảo sát và chốt nhu cầu; **tuần 3** chuẩn hóa danh mục và phát RFI/RFP; **tuần 4–5** trả lời và làm rõ; **tuần 6** demo/PoC; **tuần 7** đánh giá và thương thảo. Đây chỉ là cách hình dung luồng; dự án nhiều đơn vị, quy trình pháp lý phức tạp hoặc dữ liệu chưa đầy đủ có thể cần nhiều thời gian hơn. Mốc chính thức do kế hoạch mua sắm và quản trị dự án quyết định.

### 10.3. Kiểm soát thay đổi trong đợt RFP

Khi RFP đã phát hành, cần quản lý:

1. **Phiên bản gốc:** mã hồ sơ, ngày phát, danh sách người nhận, phụ lục yêu cầu và tiêu chí chấm.
2. **Q&A tập trung:** một đầu mối tiếp nhận, câu hỏi và câu trả lời được ghi mã, công bố cho các bên theo quy chế áp dụng.
3. **Sửa yêu cầu:** ghi bản sửa đổi/addendum; nêu yêu cầu nào thay đổi, vì sao, ảnh hưởng giá/tiến độ và hạn nộp đề xuất.
4. **Quy tắc chấm:** mọi thay đổi trọng số hoặc điều kiện loại phải qua cấp có thẩm quyền và được xử lý công bằng trước khi dùng.
5. **Lưu vết:** bản đề xuất, bản demo, bảng điểm, nhận xét khác biệt, phê duyệt và căn cứ quyết định.

Các dữ liệu thực tế gửi nhà cung cấp phải được **ẩn danh hoặc tối thiểu hóa** khi có thể; chỉ chia sẻ thông tin cần thiết theo thỏa thuận bảo mật và quy định xử lý dữ liệu. Dùng thông tin giả định hoặc dữ liệu đã khử định danh cho demo nếu không cần dữ liệu cá nhân thật.

## 11. Các lỗi thường gặp khi viết RFI/RFP

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chép danh mục chức năng “ERP đầy đủ” từ mẫu có sẵn | Mọi bên đều đánh dấu “Yes”, không chứng minh phù hợp nghiệp vụ. | Bắt đầu từ quy trình trọng yếu và yêu cầu demo ngoại lệ. |
| Yêu cầu “real-time, nhanh, linh hoạt, bảo mật” | Không có cơ sở kiểm thử hoặc thương thảo. | Chỉ rõ sự kiện, tải, độ trễ, quyền, nhật ký và ngữ cảnh thử. |
| Chỉ nói “có hỗ trợ” | Không phân biệt native với tùy chỉnh/third-party. | Bắt trả lời bằng phân loại, phiên bản, phụ thuộc, chi phí và demo. |
| Đánh dấu tất cả là Must | Không có ưu tiên và mất không gian thương lượng. | Dựa rủi ro và tiêu chí go-live; tách Must, Should, Could và ngoài phạm vi. |
| Quên dữ liệu, tích hợp, phân quyền, cutover | Hợp đồng trông đủ tính năng nhưng triển khai phát sinh lớn. | Đưa yêu cầu triển khai và bằng chứng vận hành vào RFP/SOW. |
| Đặt KPI kinh doanh như cam kết kỹ thuật vô điều kiện | Tranh chấp khi nguyên nhân phụ thuộc nhân lực, dữ liệu, tổ chức. | Định nghĩa baseline, phép đo, điều kiện và phần trách nhiệm từng bên. |
| Demo do nhà cung cấp tự chọn | Chỉ thấy kịch bản đẹp, không thấy ngoại lệ/rủi ro. | Phát cùng script và dữ liệu mẫu; chấm theo kết quả quan sát. |
| So sánh giá khác phạm vi | Chọn sai TCO; nhiều CR và phí hỗ trợ phát sinh. | Chuẩn hóa bảng báo giá, nêu assumptions, exclusions, đơn giá thay đổi. |
| Thay đổi tiêu chí trong lúc chấm | Thiếu minh bạch, khó truy vết hoặc kiểm toán. | Khóa rubric, quản lý addendum và phê duyệt thay đổi đúng quy chế. |

## 12. Bài thực hành: chuyển nhu cầu thành một phần RFP

Tiếp tục bối cảnh An Phú ở mục 5. Một cuộc họp ghi nhận ba phát biểu:

1. “Báo cáo tồn kho lúc nào cũng phải đúng, bán hàng không được hứa giao khi kho hết.”
2. “Kế toán muốn chuyển tất cả công nợ còn mở từ ba pháp nhân, không sai lệch số tiền.”
3. “Giám đốc muốn xem doanh thu từng pháp nhân và toàn tập đoàn, nhưng không muốn người dùng chi nhánh thấy dữ liệu của pháp nhân khác.”

**Yêu cầu thực hành:**

- Xác định các **quy trình trọng yếu** liên quan, những dữ liệu/hệ thống và chủ sở hữu phải mời workshop.
- Viết ít nhất **sáu Requirement ID** (mỗi phát biểu tối thiểu hai yêu cầu), gồm điều kiện/ngoại lệ, mức ưu tiên và một bằng chứng kiểm chứng được.
- Xác định những thông số còn **TBD** (ví dụ độ trễ tồn kho, ngưỡng đối soát, quyền liên pháp nhân) và ai quyết định.
- Viết **ba câu hỏi RFI** nếu chưa rõ năng lực thị trường, rồi chọn **hai kịch bản demo RFP** để so sánh nhà cung cấp.
- Nêu **hai điều kiện loại**, **ba tiêu chí có trọng số**, và các phần chi phí/phụ thuộc có khả năng bị bỏ sót.

### Tự đối chiếu

Một cách tách phù hợp là:

- `O2C-I-001`: dữ liệu khả dụng bán hàng cần được đồng bộ với trạng thái tồn kho theo nguồn đã xác định; kịch bản mất kết nối và thời gian trễ phải được làm rõ. `O2C-F-002`: khi không đủ tồn khả dụng, có chính sách giữ hàng, cảnh báo hoặc chặn xác nhận đơn theo quy tắc nghiệp vụ.
- `MIG-D-002`: nạp công nợ mở theo pháp nhân, đối tượng và chứng từ còn hiệu lực. `MIG-D-003`: xuất bảng đối soát số dư nguồn–đích và xác nhận chênh lệch theo nguyên tắc do Finance Owner phê duyệt.
- `RPT-F-001`: báo cáo doanh thu theo pháp nhân và hợp nhất theo các quy tắc chỉ tiêu được xác nhận. `SEC-C-002`: giới hạn đọc dữ liệu theo vai trò và pháp nhân, có kiểm thử truy cập trái phép và log.

Các kịch bản demo hữu ích gồm **đơn bán vượt lượng tồn khả dụng khi WMS cập nhật trễ** và **báo cáo hợp nhất khi một người dùng chỉ có quyền ở một pháp nhân**. Với migration, nên yêu cầu thêm mẫu **đối soát công nợ có chứng từ trùng/thiếu và chênh lệch**; có thể thực hiện PoC khi dữ liệu giả định quá đơn giản.

Một đáp án tốt không tự kết luận thời gian trễ là 0 giây, không lấy một tỷ lệ thành công nạp dữ liệu để thay cho đối soát tiền, và không coi khả năng tạo báo cáo hợp nhất là bằng chứng rằng quyền truy cập đã an toàn.

## 13. Checklist phát hành RFI/RFP

- [ ] Mục tiêu và phạm vi ERP được Sponsor và các chủ quy trình xác nhận; có phân biệt yêu cầu hiện tại với tương lai.
- [ ] Đã chọn các quy trình **end-to-end** quan trọng, có luồng chuẩn, ngoại lệ, điểm kiểm soát và người sở hữu.
- [ ] Mỗi yêu cầu có mã, nguồn gốc, ưu tiên, phạm vi áp dụng, mô tả đủ rõ và bằng chứng cần chứng minh.
- [ ] Các giả định/điểm **TBD** có người chịu trách nhiệm và lịch xác nhận; không ngầm coi là cam kết của nhà cung cấp.
- [ ] Đã phân biệt mục đích **RFI** (khảo sát năng lực) với **RFP** (đề xuất có phạm vi, cách đáp ứng và chi phí).
- [ ] Đã bao phủ dữ liệu, tích hợp, phân quyền/SoD, an ninh, hiệu năng, địa phương hóa, migration, kiểm thử, cutover, hypercare và bàn giao theo phạm vi.
- [ ] Có kịch bản demo/PoC chung, dữ liệu mẫu, rubric và quy trình xử lý câu hỏi công bằng.
- [ ] Có điều kiện loại, ma trận điểm trọng số, bảng báo giá TCO và cách lưu vết quyết định.
- [ ] Có yêu cầu phân định trách nhiệm giữa hãng phần mềm, đối tác triển khai và doanh nghiệp; ràng buộc nghiệm thu và thay đổi sẽ được chuyển vào hợp đồng/SOW.
- [ ] Procurement/Legal và cấp có thẩm quyền đã duyệt phiên bản RFI/RFP và quy trình phát hành.

**Kết luận:** RFI/RFP có giá trị khi chuyển được nhu cầu kinh doanh thành **bằng chứng có thể so sánh và kiểm chứng**. Chọn đúng quy trình trọng yếu, mô tả ngoại lệ, phân rõ mức ưu tiên và yêu cầu nhà cung cấp giải thích *cách* đáp ứng sẽ tạo nền tảng vững hơn cho quyết định chọn ERP, thiết kế chi tiết, kiểm thử, nghiệm thu và go-live.
