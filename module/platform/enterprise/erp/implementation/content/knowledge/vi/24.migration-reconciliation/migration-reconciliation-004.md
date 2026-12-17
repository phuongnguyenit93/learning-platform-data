# Đối chiếu sổ phụ với sổ cái và tổng hợp báo cáo

## 1. Mục tiêu của đối chiếu dữ liệu trong triển khai ERP

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Đối chiếu sổ phụ với sổ cái là một kiểm soát quan trọng để chứng minh dữ liệu sau migration phản ánh đúng nghĩa vụ, tài sản, số dư và giao dịch của doanh nghiệp.

**Sổ phụ (subledger)** ghi chi tiết theo đối tượng nghiệp vụ. Ví dụ:

- Sổ phụ phải thu (Accounts Receivable – AR) theo khách hàng, hóa đơn, hạn thanh toán và khoản thu.
- Sổ phụ phải trả (Accounts Payable – AP) theo nhà cung cấp, hóa đơn và thanh toán.
- Sổ phụ tồn kho theo vật tư, lô/serial, plant, kho, vị trí và trạng thái tồn.
- Sổ phụ tài sản cố định theo mã tài sản, nguyên giá, khấu hao lũy kế và giá trị còn lại.
- Sổ chi tiết tiền gửi theo tài khoản ngân hàng, giao dịch và sao kê.

**Sổ cái (General Ledger – GL)** ghi nhận số liệu kế toán tổng hợp theo tài khoản, pháp nhân, kỳ, tiền tệ và các chiều hạch toán được cấu hình. Một số nghiệp vụ từ sổ phụ tự động ghi vào tài khoản đối ứng/kiểm soát (control account) trong GL.

Đối chiếu sổ phụ với sổ cái kiểm tra rằng tổng giá trị của các đối tượng chi tiết bằng số dư tài khoản kiểm soát tương ứng tại cùng thời điểm, cùng phạm vi và cùng cơ sở ghi nhận. Sau đó, dữ liệu được tổng hợp thành bảng cân đối thử, báo cáo tài chính, báo cáo tuổi nợ, tồn kho và các báo cáo quản trị.

Một lần migration có thể báo tải thành công, số bản ghi đủ và tổng Nợ bằng tổng Có nhưng vẫn sai khách hàng, nhà cung cấp, tài khoản, kho hoặc hạn thanh toán. Vì vậy, đối chiếu phải kiểm tra cả **tổng số** lẫn **định danh, quan hệ và chi tiết theo đối tượng**.

**Nguyên tắc:** Số tổng hợp khớp là điều kiện cần, chưa đủ. Mỗi khoản mở phải đúng khóa, đúng đối tượng, đúng số lượng/giá trị và đúng trạng thái; mọi chênh lệch phải được giải thích và có người chịu trách nhiệm.

## 2. Phân biệt các lớp đối chiếu

Không nên gộp mọi hoạt động vào một bảng so sánh tổng. Có thể chia thành các lớp:

| Lớp đối chiếu | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Nguồn với staging** | Có trích xuất đủ và đúng phạm vi không? | Số hóa đơn AR nguồn so với tệp snapshot. |
| **Staging với dữ liệu đã transform** | Mapping và chuyển đổi có giữ đúng ý nghĩa không? | AR-01 được ánh xạ sang đúng business partner. |
| **Dữ liệu đã transform với ERP đích** | Bản ghi được nạp đúng đối tượng, trường và trạng thái không? | Kho đích, tài khoản, ngày đến hạn và số tiền. |
| **Sổ phụ với GL** | Tổng chi tiết có khớp tài khoản kiểm soát không? | Tổng AR theo khách hàng bằng số dư tài khoản phải thu. |
| **Sổ cái với bảng cân đối thử** | Tổng Nợ/Có và số dư tài khoản có nhất quán không? | Tổng Nợ bằng tổng Có tại cùng kỳ. |
| **Sổ sách với chứng từ ngoài** | Số dư có khớp sao kê, hóa đơn, biên bản hoặc hồ sơ liên quan không? | Tiền gửi ngân hàng với sao kê. |
| **Báo cáo nguồn với báo cáo đích** | Các chỉ tiêu tổng hợp có cùng định nghĩa và phạm vi không? | Tuổi nợ theo khách hàng và báo cáo công nợ sau chuyển đổi. |

Mỗi lớp có nguồn bằng chứng và người xác nhận khác nhau. Đối tác triển khai có thể xác nhận log kỹ thuật; data owner, Finance, Warehouse và process owner xác nhận ý nghĩa nghiệp vụ trong phạm vi của họ.

## 3. Xác định phạm vi và nguyên tắc đối chiếu

### 3.1. Chốt cùng thời điểm và cùng phạm vi

Một phép đối chiếu chỉ có ý nghĩa khi hai phía dùng cùng:

- Pháp nhân/company code và đơn vị tổ chức.
- Ngày chốt, giờ chốt và múi giờ.
- Kỳ kế toán và trạng thái giao dịch được bao gồm.
- Đồng tiền, loại tỷ giá và quy tắc làm tròn.
- Phạm vi tài khoản, đối tượng, kho và loại tồn.
- Quy tắc ghi nhận, loại trừ, hợp nhất và xử lý giao dịch đang chuyển tiếp.

Nếu nguồn được chụp lúc 20:00 nhưng đích có thêm giao dịch lúc 20:15, chênh lệch có thể chỉ do khác thời điểm. Cần xác định giao dịch thuộc snapshot, delta hay hoạt động sau mở hệ thống; không tự coi mọi khác biệt là lỗi mapping.

### 3.2. Xác định khóa đối chiếu

Khóa cần đủ để phân biệt các đối tượng và giao dịch. Tùy miền, có thể gồm:

- AR/AP: mã khách hàng/nhà cung cấp, mã chứng từ, dòng chứng từ, công ty, tiền tệ, ngày chứng từ và hạn thanh toán.
- Tồn kho: vật tư, plant, storage location, batch/serial, stock status và đơn vị tính.
- Tài sản: mã tài sản, phân hệ, nguyên giá, ngày đưa vào sử dụng và tài khoản khấu hao.
- Ngân hàng: tài khoản ngân hàng, mã giao dịch, ngày giá trị, số tham chiếu và loại giao dịch.
- GL: company code, tài khoản, kỳ, tiền tệ và các chiều phân tích liên quan.

Không dùng tên hiển thị làm khóa duy nhất nếu tên có thể trùng hoặc thay đổi. Giữ khóa nguồn, khóa đích và bảng cross-reference để truy vết từng dòng.

### 3.3. Quy ước chênh lệch

Trong bài này dùng quy ước:

\[
\text{Chênh lệch}=\text{Số đích}-\text{Số nguồn}
\]

Theo quy ước này:

- Chênh lệch âm: số đích thấp hơn số nguồn.
- Chênh lệch dương: số đích cao hơn số nguồn.
- Chênh lệch bằng 0: hai số tổng đang so sánh bằng nhau, nhưng vẫn cần kiểm tra khóa và phân bổ chi tiết.

Phải ghi quy ước trên báo cáo để người đọc không nhầm dấu. Khi so sánh theo đối tượng, luôn giữ mã nguồn, mã đích, số nguồn, số đích và chênh lệch trong cùng một dòng.

### 3.4. Nguyên tắc không cộng trùng số dư

Nếu nạp các khoản mở AR/AP qua chức năng sổ phụ và ERP tự tạo bút toán vào tài khoản kiểm soát, không nạp thêm một lần nữa tổng số dư tương ứng vào GL. Tương tự, phải xác định cách nạp tồn kho, tài sản và số dư tài khoản để tránh vừa nạp chi tiết vừa nạp lại tổng hợp.

Trước khi chạy migration, phải chọn rõ phương pháp:

1. Nạp chi tiết sổ phụ và để ERP tạo số dư tài khoản kiểm soát; hoặc
2. Nạp số dư tổng hợp theo phương thức được thiết kế, đồng thời giữ chi tiết ở nơi khác theo chính sách.

Không trộn hai phương pháp cho cùng một số dư. Nếu một lần tải đã tạo số dư kiểm soát, lần tải tiếp theo phải nhận biết số đã có và không cộng lặp.

## 4. Thiết kế đối chiếu theo từng miền

### 4.1. Phải thu khách hàng (AR)

Đối chiếu AR theo khách hàng và chứng từ, không chỉ so sánh tổng tài khoản phải thu.

Các chiều cần kiểm tra:

- Business partner/customer đúng mã và đúng pháp nhân.
- Số hóa đơn, chứng từ nguồn, số dòng và tham chiếu.
- Số tiền, tiền tệ và số dư còn phải thu.
- Ngày hóa đơn, ngày ghi sổ và hạn thanh toán.
- Trạng thái đã thu một phần, còn mở, tranh chấp hoặc quá hạn.
- Tài khoản đối ứng/control account và chiều báo cáo.

Các phép kiểm tra:

- Tổng khoản mở theo khách hàng bằng số dư AR tương ứng trong GL.
- Tổng AR theo công ty và tiền tệ khớp tài khoản kiểm soát.
- Tuổi nợ được tính từ đúng hạn thanh toán tại ngày chốt.
- Không có khoản phải thu gán nhầm khách hàng hoặc pháp nhân.
- Khoản đã thu/đã tất toán không còn bị chuyển như khoản mở.

### 4.2. Phải trả nhà cung cấp (AP)

Đối chiếu AP theo nhà cung cấp, hóa đơn, điều khoản thanh toán và trạng thái. Cần kiểm tra mã nhà cung cấp, số hóa đơn, ngày đến hạn, tiền tệ, khoản đã thanh toán, khoản giữ lại và số dư chưa trả.

Tổng AP chi tiết phải khớp tài khoản kiểm soát phải trả trong GL. Khoản chưa thanh toán cần giữ đúng nhà cung cấp và hạn thanh toán; nếu chỉ chuyển một số dư tổng, doanh nghiệp có thể mất khả năng đối chiếu hóa đơn và thanh toán đúng hạn.

### 4.3. Tồn kho

Đối chiếu cả **số lượng** và **giá trị** theo vật tư, plant, storage location, batch/serial, trạng thái tồn và đơn vị tính.

Các kiểm tra:

- Số lượng theo UOM cơ sở và hệ số quy đổi.
- Vị trí, pháp nhân sở hữu và trạng thái unrestricted/quality inspection/blocked/in-transit.
- Batch, serial, hạn dùng và loại special stock nếu có.
- Đơn giá/giá trị định giá, tiền tệ và tài khoản tồn kho.
- Tổng giá trị tồn kho theo valuation area và tài khoản GL.

Một tổng giá trị đúng vẫn có thể che việc hàng bị chuyển nhầm kho hoặc trạng thái. Do đó phải đối chiếu theo các chiều cần thiết, không chỉ tổng toàn doanh nghiệp.

### 4.4. Tài sản cố định

Đối chiếu sổ tài sản với GL theo mã tài sản và tài khoản:

- Nguyên giá (gross acquisition cost).
- Tăng/giảm tài sản và ngày hiệu lực.
- Hao mòn/khấu hao lũy kế.
- Giá trị còn lại (net book value).
- Tài khoản nguyên giá, khấu hao lũy kế và chi phí khấu hao.
- Pháp nhân, bộ phận, trung tâm chi phí và trạng thái tài sản.

Quan hệ cơ bản:

\[
\text{Giá trị còn lại}=\text{Nguyên giá}-\text{Hao mòn lũy kế}
\]

Nếu báo cáo nguồn trình bày giá trị còn lại 90, trong khi GL ghi nguyên giá 120 và hao mòn lũy kế 30, không được nạp thêm 90 như một khoản Nợ riêng. Giá trị còn lại là chỉ tiêu tính từ hai thành phần đã ghi sổ.

### 4.5. Tiền và ngân hàng

Đối chiếu sổ chi tiết tài khoản ngân hàng với GL và sao kê ngân hàng. Kiểm tra tài khoản, ngày giao dịch/ngày giá trị, số tham chiếu, tiền tệ và trạng thái đối chiếu.

Chênh lệch có thể phát sinh từ khoản đang chuyển, séc chưa xuất trình, phí ngân hàng hoặc giao dịch chưa ghi nhận. Chỉ chấp nhận chênh lệch thời điểm khi có bằng chứng, người chịu trách nhiệm và thời hạn xử lý; không tự tạo bút toán để ép số khớp.

### 4.6. Sổ cái và bảng cân đối thử

Sau khi các sổ phụ được đối chiếu, kiểm tra:

- Tổng Nợ bằng tổng Có.
- Số dư đầu kỳ, phát sinh trong kỳ và cuối kỳ theo công thức.
- Tài khoản kiểm soát khớp tổng sổ phụ.
- Số dư theo company code, kỳ, tiền tệ và các chiều cần báo cáo.
- Tài khoản đối ứng, tài khoản tạm và tài khoản migration không còn số dư bất thường.

Bảng cân đối thử cân bằng không chứng minh tất cả phân bổ đúng. Một khoản phải thu gán nhầm khách hàng vẫn có thể làm tổng Nợ/Có cân bằng.

## 5. Quy trình đối chiếu từ nguồn đến báo cáo

~~~~mermaid
flowchart TD
    A[Chốt phạm vi và thời điểm] --> B[Chụp số dư nguồn và lưu bằng chứng]
    B --> C[Trích xuất sổ phụ và GL]
    C --> D[Chuẩn hóa khóa và mapping]
    D --> E[Đối chiếu chi tiết theo đối tượng]
    E --> F[Đối chiếu sổ phụ với tài khoản GL]
    F --> G[Đối chiếu control totals và bảng cân đối thử]
    G --> H[Phân tích chênh lệch]
    H --> I{Có sai lệch?}
    I -- Có --> J[Sửa nguồn/mapping hoặc đảo hợp lệ]
    J --> K[Chạy lại và đối chiếu lại]
    K --> E
    I -- Không --> L[Tổng hợp báo cáo và ký xác nhận]
    L --> M[Go/No-Go và lưu hồ sơ]
~~~~

### 5.1. Bước 1 – Chốt ngày và phạm vi

Lập biên bản cut-off gồm:

- Pháp nhân, phân hệ, tài khoản và miền dữ liệu.
- Ngày/giờ/múi giờ chốt.
- Loại chứng từ và trạng thái được đưa vào.
- Giao dịch đang mở, giao dịch phát sinh sau cut-off và quy tắc xử lý.
- Người khóa giao dịch, người chụp số dư và người xác nhận.

Trong cửa sổ chốt, dừng hoặc kiểm soát tác vụ nền, giao diện và người dùng ghi dữ liệu theo runbook. Nếu vẫn có giao dịch ngoại tuyến, ghi vào sổ theo dõi riêng và xác định hệ thống tiếp nhận sau khi mở lại.

### 5.2. Bước 2 – Chụp dữ liệu nguồn và tạo control totals

Trích xuất sổ phụ và GL từ cùng mốc. Lưu:

- Số lượng bản ghi theo miền/trạng thái.
- Tổng tiền theo tài khoản, tiền tệ và pháp nhân.
- Tổng số lượng tồn theo vật tư/kho/UOM.
- Nguyên giá, hao mòn và giá trị còn lại của tài sản.
- Số dư ngân hàng và trạng thái đối chiếu sao kê.
- Danh sách khoản mở, hạn thanh toán và tham chiếu chứng từ.

Lưu file raw, query/filter, timestamp, checksum, run ID và người thực hiện. Không sửa trực tiếp snapshot nguồn.

### 5.3. Bước 3 – Chuẩn hóa khóa và mapping

Áp dụng crosswalk đã được phê duyệt. Kiểm tra:

- Khóa nguồn không bị mất phần định danh có ý nghĩa.
- Mỗi khóa nguồn được ánh xạ đúng khóa đích.
- Quan hệ 1:1, N:1 hoặc 1:N có lý do và điều kiện.
- Không có khóa đích trùng ngoài dự kiến.
- Ngày hiệu lực, pháp nhân và ngữ cảnh được áp dụng đúng.

Với các khoản mở, phải đối chiếu theo khóa và số tiền; không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong phạm vi kiểm thử CD-09.

### 5.4. Bước 4 – Đối chiếu chi tiết sổ phụ

So sánh từng khoản theo đối tượng, chứng từ, hạn thanh toán, tài khoản và giá trị. Báo cáo nên có cột:

| Trường | Mục đích |
|---|---|
| Source key / source document | Truy ngược dữ liệu nguồn. |
| Target key / target document | Xác định bản ghi ERP đích. |
| Partner/material/asset/bank | Kiểm tra đúng đối tượng. |
| Due date / status / location | Kiểm tra ngữ nghĩa nghiệp vụ. |
| Source amount/quantity | Giá trị và số lượng nguồn. |
| Target amount/quantity | Giá trị và số lượng đích. |
| Difference (target − source) | Hiển thị dấu và mức chênh lệch. |
| Result / reason / owner | Pass, fail, exception và người xử lý. |

### 5.5. Bước 5 – Đối chiếu sổ phụ với GL

Tổng hợp theo tài khoản kiểm soát, company code, tiền tệ và kỳ. Ví dụ:

\[
\text{Tổng AR open items theo company code}
=\text{Số dư tài khoản kiểm soát AR trong GL}
\]

\[
\text{Tổng AP open items theo company code}
=\text{Số dư tài khoản kiểm soát AP trong GL}
\]

Với tồn kho, tài sản và ngân hàng, cần dùng đúng tài khoản và cơ sở định giá/ghi nhận tương ứng. Nếu GL có bút toán trực tiếp vào tài khoản kiểm soát ngoài sổ phụ, phải nhận diện riêng và xác định đó có phải giao dịch được phép hay là sai quy trình.

### 5.6. Bước 6 – Đối chiếu bảng cân đối thử và báo cáo

Sau khi tài khoản kiểm soát khớp:

- Kiểm tra tổng Nợ/Có và số dư theo tài khoản.
- Tổng hợp theo pháp nhân, kỳ và tiền tệ.
- Tạo báo cáo tuổi nợ AR/AP, tồn kho, tài sản và tiền.
- Kiểm tra mapping tài khoản sang chỉ tiêu báo cáo.
- Đảm bảo không cộng trùng giá trị gộp và giá trị ròng.
- So sánh các báo cáo nguồn/đích theo cùng định nghĩa và phạm vi.

### 5.7. Bước 7 – Phân loại, xử lý và chạy lại

Mỗi chênh lệch phải được phân loại: lỗi khóa/mapping, thiếu hoặc trùng bản ghi, khác thời điểm, sai đơn vị/tỷ giá, sai trạng thái, sai tài khoản, lỗi tải hoặc bút toán nguồn chưa được ghi nhận.

Sửa dữ liệu nguồn hoặc mapping theo thẩm quyền. Trong môi trường thử, dùng thủ tục reset hoặc đảo hợp lệ; không nạp chồng để “bù” dữ liệu. Giữ nguyên log lần chạy cũ, tạo run ID mới và đối chiếu lại từ các bước bị ảnh hưởng.

### 5.8. Bước 8 – Ký xác nhận và quyết định vận hành

Mỗi owner ký theo miền và bằng chứng. Finance xác nhận AR/AP/GL; Warehouse xác nhận số lượng và giá trị tồn; người phụ trách tài sản xác nhận nguyên giá/khấu hao; Treasury xác nhận ngân hàng; Operations xác nhận thời gian, kết nối và khả năng phục hồi; ban chỉ đạo quyết định Go/No-Go theo thẩm quyền.

## 6. Cách đọc chênh lệch và tìm nguyên nhân

### 6.1. Các nhóm nguyên nhân

| Nhóm nguyên nhân | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| Sai khóa/mapping | Tổng vẫn khớp nhưng số dư theo đối tượng lệch. | So sánh source key, target key, crosswalk và lịch sử chuẩn hóa. |
| Thiếu/trùng bản ghi | Tổng số lượng hoặc tổng tiền lệch. | Đối chiếu count, external key, batch/run ID và trạng thái load. |
| Khác thời điểm | Chênh lệch phát sinh quanh cut-off. | So sánh timestamp, delta, giao dịch đang xử lý và log interface. |
| Sai UOM/đơn vị | Số lượng hoặc giá trị tồn sai theo vật tư/kho. | Kiểm tra base UOM, hệ số, chiều quy đổi và rounding. |
| Sai currency/rate | Giá trị quy đổi lệch nhưng số tiền gốc khớp. | Kiểm tra currency code, rate type, rate date, direction và precision. |
| Sai trạng thái | Giao dịch đã đóng bị mở hoặc nghĩa vụ còn lại bị mất. | Đối chiếu trạng thái nguồn, điều kiện thực tế và status crosswalk. |
| Sai tài khoản | Sổ phụ đúng nhưng control account hoặc báo cáo sai. | Kiểm tra account determination, company code và mapping GL. |
| Bút toán trực tiếp ngoài sổ phụ | GL khác sổ phụ dù dữ liệu chi tiết đã đúng. | Truy vết journal, tài khoản, người ghi và phê duyệt. |
| Làm tròn/định giá | Chênh lệch nhỏ lặp lại theo dòng hoặc lô. | Kiểm tra precision, phương pháp định giá và quy tắc làm tròn. |

### 6.2. Không dùng bút toán điều chỉnh để che lỗi mapping

Nếu một khoản phải thu của khách A bị gán sang khách B, ghi một bút toán tổng để đưa tổng AR về đúng không sửa được quan hệ khách hàng, hạn thanh toán và lịch sử thu nợ. Phải sửa mapping và khôi phục đúng đối tượng. Bút toán điều chỉnh chỉ dùng cho sai lệch kế toán có bản chất hợp lệ, có chứng từ và phê duyệt.

### 6.3. Quản lý sai lệch theo severity

- **Critical:** sai khóa khoản mở, sai pháp nhân, sai tài khoản ngân hàng, sai số lượng/tiền hoặc mất nghĩa vụ. Chặn ký xác nhận phạm vi liên quan.
- **High:** ảnh hưởng báo cáo trọng yếu hoặc nhiều giao dịch; cần xử lý trước khi mở phạm vi.
- **Medium/Low:** sai lệch không trọng yếu, có thể xử lý theo kế hoạch nếu owner chấp thuận và có biện pháp kiểm soát.

Trong tình huống CD-09, không cho phép sai khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử. Không áp dụng ngưỡng dung sai để bỏ qua các lỗi này.

## 7. Tổng hợp báo cáo từ sổ phụ và sổ cái

### 7.1. Từ chi tiết đến báo cáo tổng hợp

Một chuỗi báo cáo điển hình:

1. Chi tiết giao dịch và số dư theo đối tượng trong sổ phụ.
2. Tổng hợp sổ phụ theo tài khoản kiểm soát, pháp nhân, tiền tệ và kỳ.
3. Đối chiếu với GL và phân tích bút toán trực tiếp/ngoại lệ.
4. Lập bảng cân đối thử theo tài khoản và chiều báo cáo.
5. Ánh xạ tài khoản sang chỉ tiêu báo cáo tài chính.
6. Lập báo cáo quản trị như tuổi nợ, tồn kho theo địa điểm, tài sản theo nhóm và dòng tiền.
7. Nếu có nhiều pháp nhân, tổng hợp theo quy tắc hợp nhất và loại trừ nội bộ đã phê duyệt.

### 7.2. Bảo toàn chiều phân tích

Không chỉ tổng hợp theo tài khoản. Tùy mục đích, báo cáo cần giữ các chiều:

- Pháp nhân/company code và đơn vị kế toán.
- Khách hàng/nhà cung cấp và chứng từ.
- Vật tư, plant, storage location, batch và trạng thái tồn.
- Tài sản, nhóm tài sản, bộ phận và trung tâm chi phí.
- Tài khoản ngân hàng, tiền tệ và ngày giá trị.
- Kỳ kế toán, đồng tiền giao dịch và đồng tiền báo cáo.

Nếu tổng GL khớp nhưng báo cáo tuổi nợ sai do khoản phải thu gán nhầm khách hàng, báo cáo quản trị và thu hồi công nợ vẫn sai. Chiều báo cáo phải truy được về bản ghi nguồn và khóa đích.

### 7.3. Tổng hợp đa tiền tệ

Không cộng trực tiếp các số tiền khác tiền tệ. Cần xác định:

- Currency gốc và currency báo cáo.
- Loại tỷ giá, ngày tỷ giá và nguồn tỷ giá.
- Quy tắc làm tròn và xử lý chênh lệch.
- Phạm vi hợp nhất và loại trừ giao dịch nội bộ nếu áp dụng.

Báo cáo nên cho phép truy ngược số tiền gốc, tỷ giá và giá trị quy đổi. Khi so sánh nguồn/đích, phải dùng cùng rate type/date hoặc giải thích rõ vì sao khác.

### 7.4. Tránh cộng trùng giá trị gộp và giá trị ròng

Với tài sản cố định, báo cáo có thể trình bày nguyên giá, hao mòn lũy kế và giá trị còn lại. Giá trị còn lại là chỉ tiêu tính, không phải một khoản độc lập cộng thêm vào nguyên giá. Với tồn kho, cần tránh cộng cả giá trị ở cấp bin và tổng storage location nếu hai cấp đang biểu diễn cùng một lượng hàng. Với AR/AP, không cộng tổng sổ phụ lần nữa vào GL khi GL đã nhận bút toán tự động từ sổ phụ.

## 8. Ví dụ thực hành CD-09: số dư chốt và đối chiếu R1

### 8.1. Bối cảnh và điều kiện diễn tập

**Nhánh thực hành:** chuyen-doi. **Mã tình huống:** CD-09 – Diễn tập chuyển đổi và quyết định vận hành.

Công ty CT09 sử dụng VND. Giờ Việt Nam, chốt dữ liệu nguồn lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các giá trị trong bảng tính bằng **triệu đồng**.

Hai phương án diễn tập có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Mỗi phương án/lần chạy phải có mã run và bằng chứng riêng để tránh nhầm kết quả.

### 8.2. Danh sách khoản mục nguồn và khóa đích đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu VND) | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn tại ngày chốt. |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn tại ngày chốt. |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán. |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng. |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30. |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê. |

Tại ngày 30/09, khoản AR-01 đã quá hạn vì hạn thanh toán 25/09; AR-02 chưa đến hạn vì hạn thanh toán 12/10. Phân loại tuổi nợ phải dựa trên đúng khách hàng và hạn thanh toán, không chỉ dựa vào tổng AR.

### 8.3. Bảng cân đối thử nguồn

Bên Nợ gồm:

- Phải thu: 80 + 50 = 130.
- Tồn kho: 60.
- Nguyên giá tài sản: 120.
- Tiền gửi: 40.

\[
\text{Tổng Nợ}=130+60+120+40=350
\]

Bên Có gồm:

- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.

\[
\text{Tổng Có}=30+70+250=350
\]

**Kết quả: Cân bằng số học.** Tổng Nợ và Tổng Có đều bằng **350 triệu VND**.

Giá trị còn lại của tài sản là:

\[
120-30=90\ \text{triệu VND}
\]

Giá trị 90 triệu trong dòng tài sản là giá trị còn lại dùng để trình bày; không ghi thêm 90 vào sổ cái. GL đã có nguyên giá 120 bên Nợ và hao mòn lũy kế 30 bên Có.

Nếu nạp khoản mở AR/AP qua sổ phụ và ERP tự tạo số dư tài khoản kiểm soát, không nạp thêm tổng AR 130 hoặc AP 70 vào GL lần nữa. Phải xác nhận phương pháp nạp đã chọn trước khi chạy.

### 8.4. Lỗi mapping trong lượt R1

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa **09**. Bảng ánh xạ được sửa tay nhưng ghép nhầm:

- AR-01 (80 triệu, khách A-09, quá hạn) sang BP-B.
- AR-02 (50 triệu, khách B-09, chưa đến hạn) sang BP-A.

Sau R1, hệ thống vẫn có hai khoản phải thu, tổng AR vẫn là 130 triệu và bảng cân đối thử vẫn cân. Tuy nhiên, số dư theo khách hàng đã bị hoán đổi:

| Khách hàng | Số nguồn đúng | Số đích R1 | Chênh lệch đích − nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **−30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Tổng chênh lệch bằng 0 vì hai khoản bị hoán đổi cho nhau. Đây là ví dụ điển hình cho thấy tổng GL cân và tổng AR khớp vẫn không chứng minh dữ liệu đúng. Khoản quá hạn của khách A-09 đang bị gán sang BP-B, còn khoản chưa đến hạn của khách B-09 bị gán sang BP-A. Báo cáo tuổi nợ, nhắc nợ, hạn mức tín dụng và lịch sử khách hàng sẽ sai.

### 8.5. Cách xử lý R1

1. Giữ nguyên nhật ký R1 và báo cáo chênh lệch; không xóa dấu vết lượt chạy sai.
2. Đánh dấu hai dòng AR-01 và AR-02 bị ánh xạ sai, lưu khóa nguồn, khóa đích sai và khóa đích đúng.
3. Sửa crosswalk và quy tắc chuẩn hóa để giữ phần định danh A/B; không làm mất tiền tố có ý nghĩa.
4. Dùng thủ tục reset hoặc đảo hợp lệ trong môi trường thử trước khi chạy R2.
5. Xác nhận các bản ghi R1 đã được đặt lại/đảo và không còn tác động đến số dư trước khi nạp lại.
6. Chạy R2 với cùng đầu vào và mapping đã sửa; mỗi khóa nguồn chỉ có đúng một dòng đích.
7. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Không nạp chồng hai khoản mới lên hai khoản R1 sai. Làm như vậy có thể khiến tổng AR tăng thành 260 triệu hoặc tạo bản ghi trùng, dù lỗi gốc chỉ là sai mapping. Môi trường đích trong tình huống này có thể đặt lại; vẫn phải dùng đúng thủ tục và giữ nhật ký.

### 8.6. Nhánh kiểm thử riêng cho dữ liệu bắt buộc bị thiếu

Trong một nhánh thử riêng, cố ý bỏ trường bắt buộc của BP-B để kiểm tra:

- Bản ghi BP-B có bị từ chối hoặc đưa vào quarantine đúng rule không.
- Khoản mở AR-02 phụ thuộc BP-B có bị chặn, không nạp trước master data hợp lệ không.
- Các bản ghi không phụ thuộc có thể tiếp tục theo thiết kế hay phải dừng cả batch.
- Log chỉ rõ khóa, trường thiếu, rule và nguyên nhân từ chối.
- Sau khi bổ sung trường và xác nhận, thứ tự tải lại có thể chạy an toàn.

Đây là nhánh kiểm thử độc lập, không thay đổi kết quả R2 đúng của bộ dữ liệu chính. Không tạo business partner giả hoặc tự gán AR-02 sang một khách hàng khác để vượt qua validation.

## 9. Kiểm tra sau R2 và giao dịch thử

### 9.1. Kết quả cần đạt của R2

Sau khi sửa mapping và đặt lại/đảo hợp lệ R1, R2 phải khôi phục:

- AR-01 → BP-A: 80 triệu, khách A-09, hạn 25/09, quá hạn.
- AR-02 → BP-B: 50 triệu, khách B-09, hạn 12/10, chưa đến hạn.
- Tổng AR: 130 triệu, không có bản ghi trùng cho hai khóa nguồn.
- Các số dư AP, tồn kho, tài sản và ngân hàng khớp phạm vi nguồn.
- Tổng Nợ/Có vẫn là 350 triệu VND.

Chỉ ký khi khóa, số lượng và tiền của từng khoản mở đúng; không chấp nhận sai lệch ở các trường này trong bài thử.

### 9.2. Thu thử 20 triệu trên bản sao sau R2

Trong bản sao sau R2, thử thu **20 triệu VND** cho AR-01. Nếu ghi nhận đúng:

- BP-A còn phải thu: 80 − 20 = **60 triệu VND**.
- BP-B còn phải thu: **50 triệu VND**.
- Tổng AR còn lại: 60 + 50 = **110 triệu VND**.
- Tiền gửi NH-01 tăng từ 40 lên **60 triệu VND**.

Bút toán thu tiền làm giảm phải thu 20 triệu và tăng tiền gửi 20 triệu; tổng tài sản không đổi do chỉ chuyển từ khoản phải thu sang tiền. Nếu được ghi nhận đầy đủ vào GL, tài khoản kiểm soát AR giảm 20 và tài khoản ngân hàng tăng 20; bảng cân đối thử vẫn cân.

Giao dịch thu thử này chỉ dùng để kiểm tra quy trình sau R2. **Loại giao dịch thử khỏi biên bản số dư tại thời điểm chốt 20:00 ngày 30/09/2026.** Không cộng nó vào số dư mở đầu 130 AR và 40 tiền gửi của CD-09.

## 10. Đồng hồ diễn tập và quyết định Go/No-Go

### 10.1. Lịch diễn tập CD-09

| Giờ Việt Nam | Mốc và bằng chứng |
|---|---|
| **20:00–20:30** | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi. |
| **20:30–21:40** | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử. |
| **21:40–22:10** | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi. |
| **22:10** | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút. |
| **00:00 ngày 01/10** | Hạn đưa hệ thống đã xác minh trở lại phục vụ. |

### 10.2. Tính mốc quyết định cuối

Quay lui cần:

- Khôi phục: 45 phút.
- Xác minh sau khôi phục: 15 phút.
- Dự phòng: 15 phút.

\[
45+15+15=75\ \text{phút}
\]

Hạn đưa hệ thống trở lại là 00:00. Vì vậy mốc quyết định cuối để bắt đầu quay lui là:

\[
00{:}00-75\ \text{phút}=22{:}45
\]

Nếu tiếp tục theo ước lượng ban đầu tại 22:10, R2 chỉ được xác nhận lúc 23:10 (40 phút sửa/chạy và 20 phút kiểm chứng). Thời điểm 23:10 đã qua mốc 22:45; nếu khi đó phát hiện vấn đề khác, không còn đủ 75 phút để khôi phục, xác minh và giữ dự phòng trước 00:00.

Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định **hoãn** và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10 để mới quyết định.

### 10.3. Điều kiện của lần diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước **22:35**. Chỉ được phê duyệt khi đồng thời xác nhận:

- Số dư, sổ phụ và GL đối chiếu đạt.
- Phân quyền và phạm vi tổ chức đúng.
- Kết nối, giao diện và tác vụ nền hoạt động.
- Khả năng phục hồi đã được xác nhận.
- Nhân sự trực và đầu mối escalation sẵn sàng.
- Các ngoại lệ và giao dịch ngoại tuyến có quy trình tiếp nhận rõ.

Việc hoàn tất trước 22:35 là điều kiện thời gian của lần diễn tập trong tình huống; không thay thế các điều kiện nghiệp vụ và kỹ thuật khác.

### 10.4. Xử lý đơn ngoại tuyến OFF-09

Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55** phải được nhập đúng một lần trên hệ thống được chọn, sau khi mở giao dịch. Cần ghi lại người tiếp nhận, hệ thống nhận, thời điểm nhập, mã chứng từ đích và trạng thái xử lý.

OFF-09 phát sinh sau ảnh chốt 20:00 nên **không được cộng vào biên bản số dư tại thời điểm chốt**. Khi mở lại hệ thống, phải kiểm tra hàng đợi ngoại tuyến và giao diện để tránh nhập trùng hoặc bỏ sót. Chọn một hệ thống ghi nhận chính cho giao dịch này và bảo đảm hệ thống còn lại không tiếp tục tạo bản ghi thứ hai.

## 11. Tổng hợp báo cáo và hồ sơ bàn giao

### 11.1. Báo cáo đối chiếu cần có

Một bộ báo cáo hoàn chỉnh cho CD-09 nên gồm:

1. **Báo cáo số dư nguồn:** số dư tại 20:00, 30/09/2026 theo khoản mục và tài khoản.
2. **Báo cáo mapping:** khóa nguồn, khóa đích đúng, khóa đích thực tế, phiên bản crosswalk.
3. **Báo cáo AR theo đối tác:** số dư, chứng từ, hạn thanh toán, trạng thái quá hạn và chênh lệch.
4. **Báo cáo AP:** nhà cung cấp, khoản chưa thanh toán và tài khoản kiểm soát.
5. **Báo cáo tồn kho:** vật tư, số lượng, đơn vị, plant/kho/vị trí và giá trị.
6. **Báo cáo tài sản:** nguyên giá, hao mòn lũy kế, giá trị còn lại và tài khoản.
7. **Báo cáo ngân hàng:** số dư GL, sổ chi tiết và sao kê.
8. **Bảng cân đối thử:** tổng Nợ/Có và số dư theo tài khoản.
9. **Báo cáo chênh lệch R1/R2:** trước và sau sửa, có lý do và trạng thái.
10. **Biên bản quyết định vận hành:** Go/No-Go, hoãn hoặc quay lui, người quyết định và thời điểm.

### 11.2. Bằng chứng cần lưu

- Mã lượt chạy, công cụ và môi trường tương ứng từng phương án.
- Thời điểm bắt đầu/kết thúc, snapshot và checksum.
- Khóa sai và khóa đúng, bảng mapping trước/sau.
- Báo cáo chênh lệch trước và sau R2.
- Log reset/đảo R1 và log chạy R2.
- Bằng chứng đối chiếu đối tác, chứng từ, hạn thanh toán và tài khoản.
- Kết quả nhánh thử thiếu trường bắt buộc của BP-B.
- Kết quả giao dịch thu thử 20 triệu và bằng chứng loại khỏi số dư chốt.
- Nhật ký tiếp nhận và xử lý OFF-09.
- Bản phục hồi, thời gian khôi phục, xác minh và danh sách nhân sự trực.

Phải phân biệt ba loại hồ sơ:

- **Nhật ký kỹ thuật:** job, API, batch, lỗi, retry, log hệ thống và thao tác reset/restore.
- **Xác nhận nghiệp vụ:** Finance, Warehouse, Operations và các owner xác nhận dữ liệu thuộc trách nhiệm.
- **Biên bản quyết định dự án:** ban chỉ đạo ghi quyết định Go/No-Go/hoãn/quay lui và lý do.

Ba loại hồ sơ bổ trợ nhau, không thay thế nhau.

### 11.3. Trách nhiệm ký xác nhận

| Vai trò | Phạm vi xác nhận |
|---|---|
| Trưởng tài chính | Đối chiếu công nợ và sổ cái; xác nhận AR/AP và tổng hợp tài chính. |
| Trưởng kho | Số lượng, đơn vị, vị trí và giá trị tồn kho. |
| Trưởng vận hành | Thời gian thực hiện, khả năng phục hồi, tác vụ/giao diện và nguồn lực trực. |
| Chủ nghiệp vụ | Xác nhận dữ liệu đúng ý nghĩa và không có sai lệch trọng yếu trong phạm vi. |
| Ban chỉ đạo | Quyết định cuối cùng về Go/No-Go, hoãn hoặc quay lui. |
| Đối tác/migration lead | Cung cấp log, báo cáo kỹ thuật, mapping và bằng chứng thực thi. |

Không ký thay cho một miền dữ liệu ngoài thẩm quyền. Chữ ký phải gắn với phạm vi, phiên bản dữ liệu, mốc thời gian và báo cáo đối chiếu cụ thể.

## 12. KPI và điều kiện kiểm soát

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ khoản mở khớp khóa | Khoản mở có đúng source key/target key / tổng khoản mở. | Kiểm soát mapping đối tượng. |
| Tỷ lệ khoản mở khớp số tiền/số lượng | Khoản mở không có chênh lệch tiền/số lượng / tổng khoản mở. | Bảo đảm nghĩa vụ không bị thay đổi. |
| Chênh lệch sổ phụ–GL | Tổng sổ phụ trừ tài khoản kiểm soát theo cùng phạm vi. | Kiểm tra tính toàn vẹn kế toán. |
| Tỷ lệ đối soát đạt theo miền | Miền đạt đầy đủ tiêu chí / tổng miền trong phạm vi. | Theo dõi mức sẵn sàng dữ liệu. |
| Số lỗi critical còn mở | Đếm lỗi critical chưa đóng hoặc chưa được chấp thuận hợp lệ. | Điều kiện chặn Go-Live. |
| Thời gian hoàn tất rehearsal | Từ lúc bắt đầu freeze đến khi sign-off hoàn tất. | Đánh giá khả năng đáp ứng cửa sổ cutover. |
| Thời gian quay lui thực tế | Thời gian restore và xác minh so với kế hoạch. | Kiểm tra khả năng phục hồi. |
| Tỷ lệ giao dịch ngoại tuyến được nhập đúng một lần | Giao dịch có một bản ghi đích hợp lệ / tổng giao dịch ngoại tuyến. | Ngăn bỏ sót và ghi nhận trùng sau mở hệ thống. |

Với tình huống CD-09, khóa, số lượng và tiền trên khoản mở phải khớp; không đặt dung sai cho các trường này. Tổng Nợ/Có phải cân bằng, nhưng vẫn phải kiểm tra phân bổ chi tiết. Mọi ngoại lệ khác cần owner, lý do, biện pháp kiểm soát và phê duyệt đúng thẩm quyền.

## 13. Sai lầm thường gặp khi đối chiếu và chuyển đổi

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ kiểm tra tổng Nợ bằng tổng Có. | Sai khách hàng/nhà cung cấp vẫn lọt qua. | Đối chiếu theo khóa, chứng từ, hạn và tài khoản. |
| Chỉ so sánh tổng AR/AP. | Khoản nợ bị gán nhầm đối tác hoặc kỳ hạn. | So sánh từng open item và tổng theo partner. |
| Chuẩn hóa khóa làm mất tiền tố có ý nghĩa. | Hai đối tượng khác nhau bị nhập thành một. | Giữ khóa nguồn, namespace và cross-reference. |
| Nạp cả sổ phụ lẫn số dư GL tổng hợp. | Số dư tài khoản kiểm soát bị cộng trùng. | Chọn phương pháp migration và kiểm tra posting tự động. |
| Nạp lại batch lỗi mà không kiểm tra trạng thái. | Trùng bản ghi hoặc nhân đôi số dư. | Dùng run ID, external key, reset/đảo hợp lệ và idempotency. |
| Sửa tay crosswalk nhưng không lưu phiên bản. | Không tái lập được R1/R2 và thiếu audit trail. | Version mapping, người duyệt và effective date. |
| Dùng bút toán tổng để che sai mapping. | Tổng có thể khớp nhưng chi tiết và tuổi nợ sai. | Sửa đúng khóa/đối tượng và chạy lại đối soát. |
| Không đồng bộ thời điểm snapshot. | Chênh lệch do giao dịch đến muộn bị hiểu sai. | Chốt cut-off, delta, freeze và hàng đợi ngoại tuyến. |
| Chờ đến sát hạn mới quyết định rollback. | Không còn đủ cửa sổ phục hồi. | Tính ngược mốc quyết định từ thời gian restore, verify và buffer. |
| Gộp log kỹ thuật và sign-off nghiệp vụ. | Không rõ ai chịu trách nhiệm cho dữ liệu và quyết định. | Lưu riêng run log, business sign-off và decision record. |

## 14. Bài tập áp dụng và tự đối chiếu

### 14.1. Đề bài CD-09

Công ty CT09 dùng VND, chốt nguồn lúc 20:00 ngày 30/09/2026. Các số dưới đây tính bằng triệu đồng. Hãy sử dụng các dữ kiện:

- AR-01 → BP-A: 80; khách A-09, hạn 25/09, quá hạn.
- AR-02 → BP-B: 50; khách B-09, hạn 12/10, chưa đến hạn.
- AP-01 → BP-C: 70, chưa thanh toán.
- ST-01 → PL1/K01/M01/L01: tồn kho 60, tương ứng 100 chiếc × 600.000 đồng.
- FA-01 → TS-01: giá trị còn lại 90; nguyên giá 120, hao mòn lũy kế 30.
- BK-01 → NH-01: tiền gửi 40, đã đối chiếu sao kê.
- Bảng cân đối thử nguồn: Nợ gồm AR 130, tồn kho 60, nguyên giá 120, tiền 40; Có gồm hao mòn 30, AP 70, vốn 250.

R1 đã chuẩn hóa sai A-09 và B-09 thành cùng khóa 09, sau đó ánh xạ hoán đổi AR-01 sang BP-B và AR-02 sang BP-A. Tổng AR vẫn 130 và GL vẫn cân. Dùng quy ước chênh lệch đích trừ nguồn.

Hãy trả lời:

1. Tổng Nợ và Tổng Có của bảng cân đối thử là bao nhiêu? Vì sao không cộng thêm 90 triệu giá trị còn lại tài sản vào Nợ?
2. R1 làm BP-A và BP-B lệch bao nhiêu? Vì sao tổng AR và GL cân vẫn không đủ để ký?
3. Các bước xử lý R1 và chạy R2 phải thực hiện theo thứ tự nào để không nạp trùng?
4. Nhánh thử bỏ trường bắt buộc của BP-B phải chứng minh những hành vi nào?
5. Sau R2, thu thử 20 triệu cho AR-01 thì số dư BP-A, BP-B và NH-01 là bao nhiêu? Giao dịch này có được cộng vào snapshot 20:00 không?
6. Tính mốc quyết định cuối nếu quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng trước hạn 00:00. Vì sao không thể chờ đến 23:10?
7. OFF-09 phát sinh lúc 21:55 phải được xử lý thế nào khi mở lại hệ thống?
8. Ai cần ký đối chiếu và những hồ sơ nào phải lưu trước quyết định cuối?

### 14.2. Gợi ý tự đối chiếu

1. Tổng Nợ = 130 + 60 + 120 + 40 = **350 triệu**. Tổng Có = 30 + 70 + 250 = **350 triệu**. Giá trị còn lại 90 = nguyên giá 120 − hao mòn 30; đó là chỉ tiêu ròng, không phải một khoản Nợ bổ sung.
2. BP-A thực tế R1 là 50 so với nguồn 80, chênh lệch **−30**. BP-B thực tế R1 là 80 so với nguồn 50, chênh lệch **+30**. Tổng hai chênh lệch bằng 0 nhưng khách hàng và tuổi nợ bị hoán đổi; AR-01 quá hạn đang gán sai BP-B.
3. Giữ log R1; đánh dấu hai dòng sai; sửa mapping; reset hoặc đảo hợp lệ trong môi trường thử; xác nhận không còn tác động R1; chạy R2; kiểm tra mỗi source key chỉ có một target row; đối chiếu partner, chứng từ, hạn thanh toán và tài khoản. Không nạp chồng hai khoản mới.
4. BP-B thiếu trường bắt buộc phải bị reject/quarantine; AR-02 phụ thuộc BP-B không được nạp sai thứ tự; log phải nêu rõ trường và rule; sau khi bổ sung và phê duyệt mới được tải lại.
5. BP-A còn **60 triệu**, BP-B còn **50 triệu**, NH-01 tăng từ 40 lên **60 triệu**. Tổng AR còn 110. Đây là giao dịch thử sau R2 trong bản sao, không cộng vào snapshot chốt 20:00.
6. Thời gian quay lui = 45 + 15 + 15 = **75 phút**. Mốc cuối = 00:00 − 75 phút = **22:45**. Nếu R2 chỉ được xác nhận 23:10 thì đã qua mốc đủ thời gian khôi phục và dự phòng; phải hoãn và bắt đầu quay lui trước hoặc tại 22:45.
7. OFF-09 phải được ghi nhận đúng một lần trên hệ thống được chọn sau khi mở giao dịch; lưu người nhập, thời điểm và mã đích; không đưa vào số dư ảnh chốt 20:00 và kiểm tra để không nhập trùng.
8. Trưởng tài chính ký công nợ và GL; trưởng kho ký số lượng/giá trị; trưởng vận hành xác nhận thời gian và khả năng phục hồi; chủ nghiệp vụ xác nhận dữ liệu; ban chỉ đạo ra quyết định cuối. Lưu run ID, thời điểm, khóa sai/đúng, báo cáo chênh lệch trước/sau, log kỹ thuật, xác nhận nghiệp vụ, biên bản quyết định và theo dõi OFF-09/tác vụ/giao diện sau mở lại.

## 15. Checklist trước khi ký đối chiếu và Go-Live

- [ ] Phạm vi, pháp nhân, ngày/giờ/múi giờ và trạng thái giao dịch đã được chốt.
- [ ] Snapshot nguồn và bằng chứng phục hồi được lưu.
- [ ] Source key, target key và crosswalk đúng; không mất tiền tố định danh.
- [ ] AR/AP khớp theo từng đối tác, chứng từ, hạn thanh toán, tài khoản và số tiền.
- [ ] Tồn kho khớp theo vật tư, số lượng, UOM, plant, kho, vị trí và trạng thái.
- [ ] Tài sản khớp nguyên giá, hao mòn lũy kế và giá trị còn lại.
- [ ] Tiền gửi khớp sổ chi tiết, GL và sao kê hoặc có chênh lệch thời điểm được giải trình.
- [ ] Tổng sổ phụ khớp tài khoản kiểm soát GL; không nạp trùng số dư.
- [ ] Bảng cân đối thử cân bằng và mapping tài khoản báo cáo đúng.
- [ ] Không còn lỗi critical về khóa, số lượng hoặc tiền trên khoản mở.
- [ ] R1 được lưu log; reset/đảo hợp lệ trước R2; không có bản ghi nạp chồng.
- [ ] Nhánh kiểm thử thiếu trường bắt buộc và thứ tự tải đã đạt.
- [ ] Giao dịch thử sau R2 được tách khỏi snapshot số dư chốt.
- [ ] Mốc rollback, thời gian phục hồi và dự phòng được tính ngược và diễn tập.
- [ ] Giao dịch ngoại tuyến được nhập đúng một lần sau khi mở hệ thống.
- [ ] Finance, Warehouse, Operations, owner nghiệp vụ và ban chỉ đạo ký đúng phạm vi.
- [ ] Run log, business sign-off và decision record được lưu riêng, có thể truy vết.

**Điểm cần ghi nhớ:** Đối chiếu sổ phụ với sổ cái phải đi từ từng khóa và khoản mở đến tài khoản kiểm soát, bảng cân đối thử và báo cáo tổng hợp. Tổng Nợ/Có cân bằng không chứng minh dữ liệu đúng nếu khách hàng, chứng từ, hạn thanh toán, kho hoặc trạng thái bị ánh xạ sai. Trong diễn tập chuyển đổi, phải giữ log từng lượt, sửa và chạy lại an toàn, tính mốc rollback từ hạn phục vụ, tách giao dịch sau cut-off và chỉ quyết định Go khi dữ liệu, quyền, kết nối, khả năng phục hồi và người chịu trách nhiệm đều được xác nhận.
