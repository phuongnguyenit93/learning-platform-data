# Valuation area, valuation class và price control theo dữ liệu vật tư

## 1. Mục tiêu của bài

Một lần nhận hàng có thể làm tăng số lượng tồn kho nhưng giá trị ghi vào tài khoản tồn kho không bằng giá trị mua trên PO. Hai vật tư có thể dùng cùng tài khoản tồn kho nhưng có phương pháp tính giá khác nhau. Cùng một mã vật tư ở hai plant có thể có giá trị định giá riêng, trong khi hai storage location trong cùng plant không mặc nhiên có hai mức giá kế toán riêng.

Để giải thích các kết quả đó, SAP Functional cần đọc đúng ba yếu tố trong dữ liệu vật tư:

- **Valuation area — vùng định giá:** cấp tổ chức mà tại đó hệ thống quản lý định giá vật tư.
- **Valuation class — lớp định giá:** yếu tố phân nhóm vật tư phục vụ xác định tài khoản.
- **Price control — kiểm soát giá:** phương pháp dùng giá chuẩn S hoặc giá bình quân di động V để định giá và xử lý chênh lệch.

Bài tập trung vào quan hệ giữa dữ liệu chủ, cấu hình và chứng từ. Mục tiêu không dừng ở việc tìm thấy ba trường trên màn hình: người học cần dự đoán bút toán, đối chiếu kết quả thực tế và chỉ ra vì sao một sai lệch xuất hiện.

Sau khi học, bạn có thể:

1. Xác định đúng vùng định giá của một vật tư thay vì suy ra từ tên kho.
2. Đọc lớp định giá, price control, giá, price unit và tiền tệ tại đúng cấp dữ liệu.
3. Giải thích vì sao cùng valuation class chưa bảo đảm cùng tài khoản trong mọi giao dịch.
4. Tính kết quả nhận hàng và hóa đơn đơn giản theo S hoặc V.
5. Phân biệt giá PO, giá chuẩn, giá bình quân di động và giá đơn vị thực tế cuối kỳ.
6. Nhận biết ảnh hưởng của stock coverage, đơn vị tính, thời điểm hạch toán và Material Ledger.
7. Thiết kế bộ kiểm thử có dữ liệu đầu vào, kết quả kỳ vọng và bằng chứng liên kết MM–FI.
8. Đề xuất xử lý sai lệch mà không sửa tùy tiện giá, lớp định giá hoặc cấp tổ chức.

Các ví dụ dưới đây là dữ liệu đào tạo tự chứa do bài đặt ra. Chúng không mô tả một hệ thống SAP đã được cấu hình hoặc một giao dịch đã được thực thi. Mã tổ chức, vật tư, lớp định giá và tài khoản minh họa cần được ánh xạ sang dữ liệu thật của môi trường kiểm thử trước khi thao tác.

## 2. Ba khái niệm giải quyết ba câu hỏi khác nhau

| Thành phần | Câu hỏi cần trả lời | Tác động chính | Không được suy ra chỉ từ thành phần này |
|---|---|---|---|
| Valuation area | Giá trị của vật tư được quản lý riêng ở cấp tổ chức nào? | Phạm vi dữ liệu định giá, giá và số dư liên quan | Tài khoản G/L cụ thể của mọi nghiệp vụ |
| Valuation class | Vật tư thuộc nhóm xác định tài khoản nào? | Một khóa trong xác định tài khoản tự động | Giá dùng để nhận hàng là S hay V |
| Price control | Dùng giá nào và xử lý chênh giá thế nào? | Giá trị tồn kho và phân bổ chênh lệch | Mã tài khoản G/L đầy đủ nếu chưa xem cấu hình |
| Price unit | Mức giá hiển thị áp dụng cho bao nhiêu đơn vị cơ sở? | Quy đổi giá trên một đơn vị để tính giá trị | Số lượng mua hoặc số lượng tồn thực tế |
| Valuation type, khi có split valuation | Đây là phân đoạn định giá nào bên trong vật tư/vùng định giá? | Tách các nhóm tồn có giá trị riêng theo thiết kế | Mỗi batch hoặc mỗi vị trí kho đều tự thành một phân đoạn |

Cách đọc dữ liệu hữu ích là: **vật tư nào → vùng định giá nào → phân đoạn định giá nào nếu có → lớp định giá nào → price control nào → giá/price unit/tiền tệ tại thời điểm nào**.

Nếu bỏ mất một thành phần, phép so sánh có thể sai dù số hiển thị đều có vẻ hợp lý. Ví dụ, so giá của cùng vật tư tại P901 và P902 mà không ghi plant có thể dẫn đến kết luận nhầm rằng hệ thống thay giá bất thường.

Tài liệu SAP mô tả valuation area là cấp tổ chức thực hiện định giá, đồng thời valuation class giúp gom vật tư có tính chất phù hợp để quản lý tài khoản tồn kho. Cấu trúc định giá còn bao gồm category/type trong trường hợp tách định giá. Xem [SAP Help — Valuation Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/585eb6531de6b64ce10000000a174cb4.html).

## 3. Valuation area: xác định đúng phạm vi định giá

### 3.1. Đừng đồng nhất “kho” với vùng định giá

Trong trao đổi nghiệp vụ, “kho” có thể chỉ một plant, storage location, warehouse number, khu vực hoặc bin. Các đối tượng này không có cùng vai trò trong định giá.

| Đối tượng | Vai trò cần phân biệt |
|---|---|
| Company code | Đơn vị kế toán có sổ sách và tiền tệ theo cấu hình |
| Plant | Cấp tổ chức logistics; có thể là cấp vùng định giá tùy sản phẩm/cấu hình |
| Storage location | Phân chia quản lý tồn trong plant; không tự tạo một giá S/V riêng |
| Warehouse/bin/HU | Chi tiết quản lý kho; không tự đồng nghĩa một valuation area |
| Purchasing organization | Cấp tổ chức mua hàng; không phải valuation area chỉ vì có trên PO |
| Valuation area | Phạm vi xác định của dữ liệu định giá vật tư |

Trong tài liệu SAP nói chung, có mô hình định giá theo company code hoặc plant. Phải đọc đúng mô hình của hệ thống đang triển khai. Riêng tài liệu đào tạo SAP S/4HANA Cloud Public Edition mô tả mỗi plant là một valuation area; không chuyển một lựa chọn cấu hình cũ của sản phẩm khác thành quyền thay đổi của Public Edition. Xem [SAP Learning — Setting Up Account Determination](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b).

Bài sử dụng giả định **định giá theo plant** cho toàn bộ ví dụ số. Đây là giả định bài tập, không phải kết luận về hệ thống người đọc đang dùng.

### 3.2. Cùng vật tư, hai plant, hai bộ dữ liệu định giá

Giả sử công ty đào tạo C901 có hai plant P901 và P902. Vật tư MINHHOA-V được mở rộng cho cả hai.

| Vật tư | Plant/vùng định giá | Storage location | Price control | Tồn ban đầu | Giá trị ban đầu |
|---|---|---|---|---:|---:|
| MINHHOA-V | P901 | S001 và S002 | V | 100 EA | 10.000.000 VND |
| MINHHOA-V | P902 | S001 | V | 100 EA | 15.000.000 VND |

Tại P901, giá bình quân ban đầu là 100.000 VND/EA. Tại P902, giá bình quân ban đầu là 150.000 VND/EA. Hai mức giá khác nhau không tự tạo thành lỗi vì đây là hai vùng định giá riêng trong giả định của bài.

Tồn của P901 có thể nằm ở nhiều storage location. Việc chuyển lượng giữa S001 và S002 trong cùng vùng định giá không tự tạo thêm một MAP theo storage location. Nếu chủ nghiệp vụ yêu cầu giá riêng theo chất lượng, xuất xứ hoặc mục đích sử dụng, Functional phải đánh giá mô hình được hỗ trợ, chẳng hạn split valuation, thay vì chỉ tạo thêm kho con.

Nếu một báo cáo có cột giá theo storage location, phải xác định cột đó là dữ liệu gốc, giá được phân bổ hay phép tính báo cáo. Không coi tên cột là bằng chứng rằng hệ thống quản lý một valuation area cho mỗi storage location.

### 3.3. Valuation grouping code không hợp nhất tồn và giá

Nhiều valuation area có thể được gom phục vụ xác định tài khoản. Khi cấu hình sử dụng valuation grouping code, các vùng có cùng cách xác định tài khoản có thể dùng chung nhóm thích hợp. Việc dùng chung nhóm không biến nhiều plant thành một vùng định giá và không làm MAP của chúng tự trộn.

Ví dụ, P901 và P902 có thể cùng dùng một nhóm phục vụ xác định tài khoản trong dữ liệu đào tạo nhưng vẫn có:

- Số lượng tồn riêng.
- Tổng giá trị riêng.
- MAP riêng.
- Lịch sử giao dịch riêng.

Đây là điểm cần kiểm chứng khi một người nói “hai plant dùng chung cấu hình nên phải cùng giá”. Dùng chung một khóa tài khoản và dùng chung cơ sở tính giá là hai quan hệ khác nhau.

### 3.4. Cách xác nhận vùng định giá thực tế

Không đoán mã valuation area chỉ vì mã plant thường giống nó. Hãy lập bảng ánh xạ:

| Dữ liệu cần xác nhận | Nguồn bằng chứng phù hợp |
|---|---|
| Vật tư/product | Dữ liệu chủ và chứng từ liên quan |
| Plant phát sinh giao dịch | PO, chứng từ vật tư, dữ liệu kho |
| Company code của plant | Cấu hình tổ chức hoặc ứng dụng tra cứu được phép |
| Valuation area tương ứng | Cấu hình/ứng dụng dữ liệu định giá đúng release |
| Tiền tệ đang xem | Dữ liệu kế toán/định giá, ledger hoặc currency type liên quan |
| Valuation type nếu có | Phân đoạn vật tư và chứng từ |
| Kỳ định giá | Ngày hạch toán và kỳ được chọn trên báo cáo |

Nếu cần tra bảng kỹ thuật trong môi trường cho phép, dùng quyền chỉ đọc và tài liệu đúng release. Không cập nhật bảng trực tiếp. Một ảnh chụp dữ liệu kỹ thuật không thay thế việc kiểm tra chứng từ nghiệp vụ và số dư kế toán.

### 3.5. Đổi cấp định giá là thay đổi thiết kế

Valuation area không phải một lựa chọn cá nhân mà người dùng có thể thay trên từng phiếu nhận hàng để chọn mức giá mong muốn. Thay đổi mô hình tổ chức ảnh hưởng dữ liệu định giá, tồn kho và tích hợp kế toán.

Nếu dự án muốn đổi cấp định giá hoặc tổ chức plant, phải coi đó là vấn đề thiết kế/migration với đánh giá tương thích và kế hoạch chuyển đổi. Không thử sửa cấu hình trên môi trường có số dư đang vận hành chỉ vì một ca nhận hàng đang vào tài khoản không mong muốn.

Bài này chỉ hướng dẫn đọc và kiểm chứng mô hình hiện hữu, cùng cấu hình trong môi trường đào tạo đã được phép. Nó không yêu cầu thay valuation level của một hệ thống đang chạy.

## 4. Valuation class: liên kết dữ liệu vật tư với xác định tài khoản

### 4.1. Lớp định giá không phải số tài khoản

Valuation class là một mã phân nhóm trong dữ liệu định giá của vật tư. Nó giúp xác định tài khoản tự động theo cấu hình, nhưng bản thân mã này không phải G/L account.

Ví dụ minh họa:

| Vật tư | Lớp định giá giả định | Ý nghĩa đào tạo | Tài khoản tồn kho minh họa sau xác định |
|---|---|---|---|
| MINHHOA-V | 9301 | Nhóm hàng tồn kho A | TK_TON_A |
| MINHHOA-S | 9301 | Cùng nhóm A | TK_TON_A |
| MINHHOA-B | 9302 | Nhóm hàng tồn kho B | TK_TON_B |

Các mã 9301, 9302 và nhãn tài khoản là giả định. Không có quy tắc phổ quát rằng lớp 9301 luôn là hàng thương mại hoặc phải vào một số tài khoản quốc gia nhất định.

MINHHOA-V và MINHHOA-S có thể cùng lớp 9301 nhưng một vật tư dùng V, vật tư kia dùng S. Khi đó chúng có thể đi cùng tài khoản tồn kho nhưng xử lý chênh lệch giá khác nhau. Ngược lại, cùng price control S không có nghĩa mọi vật tư cùng đi một tài khoản.

### 4.2. Quan hệ với material type và account category reference

Material type/product type quy định nhiều đặc điểm quản lý của vật tư. Trong quan hệ xác định lớp định giá được phép, account category reference liên kết loại vật tư với tập lớp định giá hợp lệ.

Luồng đọc đơn giản cho vật tư không split valuation:

**Material type → account category reference → tập valuation class được phép → valuation class đã chọn trong dữ liệu kế toán.**

Tài liệu cấu hình Product Master Data của SAP mô tả mối liên kết này và cho biết lớp định giá được phép phụ thuộc loại product thông qua account category reference. Khi một loại cho nhiều lớp hợp lệ, người tạo vật tư vẫn phải chọn lớp phù hợp nghiệp vụ; không mặc nhiên có đúng một lớp. Xem [SAP Help — Configuration for Product Master Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/12bab35139d44796a36d52717c4b1a48.html).

Trong bài, giả định material type đào tạo ZRAW được cấu hình cho phép 9301 và 9302. Điều kiện “được phép chọn” chỉ là kiểm tra hợp lệ kỹ thuật. Quyết định chọn nhóm A hay B phải căn cứ chính sách phân loại tài khoản của doanh nghiệp.

Không dùng tên “raw material”, “trading goods” hoặc một material group để suy ra trực tiếp lớp định giá. Cần tra quan hệ thực tế và dữ liệu đã lưu.

### 4.3. Các yếu tố khác cùng tham gia xác định tài khoản

Để giải thích tài khoản của một dòng kế toán, cần xem các yếu tố áp dụng cho transaction/event key đang xét, thường bao gồm:

- Chart of accounts của company code.
- Transaction/event key do nghiệp vụ và cấu hình liên quan xác định.
- Valuation grouping code nếu được sử dụng.
- Valuation class nếu quy tắc của khóa tài khoản phụ thuộc lớp này.
- Account modifier/general modification khi nghiệp vụ yêu cầu.
- Những quy tắc bổ sung thuộc thiết kế thực tế.

Không phải mọi transaction key đều dùng toàn bộ cùng một tập khóa. Đặc biệt, không áp lớp định giá của tài khoản tồn kho thành một điều kiện bắt buộc giống hệt cho mọi dòng WRX hoặc đối ứng khác.

Một bảng minh họa cho cấu hình đã giả định có thể là:

| Sự kiện/khóa minh họa | Cơ sở đọc trong bài | Tài khoản mô phỏng |
|---|---|---|
| BSX — tồn kho | Tổ chức/nhóm định giá + lớp 9301 + các khóa áp dụng | TK_TON_A |
| BSX — tồn kho | Cùng điều kiện nhưng lớp 9302 | TK_TON_B |
| WRX — GR/IR | Quy tắc GR/IR của cấu hình bài | TK_GRIR |
| PRD — chênh lệch giá | Quy tắc chênh giá được cấu hình | TK_CHENH_GIA |
| Đối ứng xuất dùng | Transaction key và account modifier áp dụng | TK_CHI_PHI |

Đây là mô hình để truy vết, không phải cấu hình OBYC đầy đủ. Bài không hướng dẫn điền các số tài khoản mẫu vào hệ thống thật. Tài khoản cần tồn tại, được mở trong company code, phù hợp loại tài khoản và các yêu cầu hạch toán liên quan.

### 4.4. Hai lỗi suy luận thường gặp

**“Cùng valuation class thì mọi bút toán phải cùng tài khoản.”** Sai vì nghiệp vụ nhận hàng, xuất dùng, chênh lệch giá và các company code/chart khác nhau có thể đi các quy tắc khác nhau.

**“Đổi valuation class là cách đổi giá vật tư.”** Sai vì lớp chủ yếu phục vụ phân nhóm xác định tài khoản. Muốn phân tích chênh lệch giá phải đọc price control, mức giá, price unit, giao dịch và kỳ; không thay lớp để ép giá trị về số mong muốn.

Khi một giao dịch vào tài khoản không đúng kỳ vọng, trước hết tái dựng khóa xác định tài khoản. Chỉ sau khi chứng minh dữ liệu chủ sai mới đề nghị đổi lớp. Nếu master đúng nhưng cấu hình mapping sai, sửa mapping theo quy trình thay đổi; không đổi vật tư đúng để chạy theo cấu hình sai.

## 5. Price control: đọc S và V cùng mức giá, price unit

### 5.1. Price control nằm trong dữ liệu định giá

Trong màn hình cổ điển, thông tin thường được đọc tại Accounting 1 của material master. Trong ứng dụng Fiori hoặc dữ liệu API, trường có thể nằm trong nhóm valuation/accounting tương ứng. Phải chọn đúng material, valuation area và valuation type nếu có.

| Giá trị | Tên thường gặp | Cách hiểu cho kỳ hiện tại của ví dụ |
|---|---|---|
| S | Standard price | Định giá theo giá chuẩn; chênh lệch mua/giá chuẩn được phân tích riêng |
| V | Moving average price | Tổng giá trị và số lượng tồn quyết định MAP; một số chênh lệch làm cập nhật tồn và giá |
| Price unit | Đơn vị giá | Số đơn vị cơ sở mà mức giá ghi nhận đang tham chiếu |
| Standard price | Giá chuẩn | Chỉ có ý nghĩa định giá hiện tại khi đúng phương pháp và dữ liệu/kỳ đang xét |
| Moving average price | Giá bình quân di động | Không được dùng thay giá chuẩn chỉ vì trường này cũng có giá trị |
| Currency | Tiền tệ | Bắt buộc ghi cùng mức giá và giá trị |

Tài liệu SAP phân biệt S và V qua cách xử lý chênh lệch phát sinh khi nhận hàng hoặc nhận hóa đơn. Đối với V, số hiển thị có thể được làm tròn; tính toán định giá cần đối chiếu tổng giá trị và tổng số lượng chứ không chỉ nhân lại một giá đã làm tròn. Xem [SAP Help — Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/6a5eb6531de6b64ce10000000a174cb4.html).

Price control không phải lựa chọn “lấy giá PO hay giá bán”. Nó điều khiển định giá tồn kho và xử lý chênh lệch trong phạm vi dữ liệu kế toán liên quan.

### 5.2. S: giá chuẩn của kỳ và chênh lệch

Trong ví dụ đơn giản dùng S, một giá chuẩn đang có hiệu lực làm cơ sở cho giá trị tồn. Nếu giá mua cao hơn giá chuẩn, phần vượt không tự làm giá chuẩn tăng sau mỗi GR/IV; nó được phân tích vào tài khoản chênh lệch theo cấu hình và các chiều dữ liệu liên quan.

Giá chuẩn thường có quan hệ với quy trình costing và phê duyệt giá của doanh nghiệp. Không có nghĩa giá chuẩn bất biến mãi mãi: thay giá, đánh giá lại hoặc xử lý cuối kỳ là các quy trình riêng có kiểm soát.

Khi đọc một vật tư S:

1. Xác nhận đúng kỳ hiện tại và vùng định giá.
2. Đọc Standard Price cùng Price Unit.
3. Tìm giao dịch giá hoặc cost estimate đã làm giá có hiệu lực khi cần giải thích nguồn giá.
4. Tách giá trị tồn theo giá chuẩn khỏi các chênh lệch của kỳ.
5. Đọc chứng từ Material Ledger/Actual Costing nếu phạm vi phân tích đi tới cuối kỳ.

Không kết luận “giá mua 120.000 nhưng tồn chỉ tăng 100.000 mỗi EA nên hệ thống mất 20.000”. Phải tìm đối ứng chênh lệch trên chứng từ để giải thích tổng Nợ/Có.

### 5.3. V: bình quân theo giá trị và lượng

Trong ví dụ không có ngoại lệ phức tạp, MAP trên một đơn vị cơ sở được tính:

**MAP = tổng giá trị tồn / tổng lượng tồn.**

Khi tồn ban đầu là 100 EA có giá trị 10.000.000 và nhận thêm 100 EA có giá trị 12.000.000, tổng thành 200 EA và 22.000.000. MAP là 110.000/EA; không phải trung bình số học của mọi giá mua nếu các lượng mua khác nhau.

Ví dụ lượng không bằng nhau: 100 EA giá 100.000 và 50 EA giá 130.000 cho tổng 150 EA, giá trị 16.500.000, MAP 110.000. Trung bình số học (100.000 + 130.000)/2 = 115.000 không đại diện đúng giá trị tồn.

V cũng không có nghĩa mọi chênh lệch luôn được phân bổ hết vào tồn kho. Nếu một phần hàng đã xuất trước khi hóa đơn đến, hệ thống phải xét lượng tồn đủ để mang phần chênh lệch. Ngoại lệ stock coverage được minh họa ở phần riêng; không áp kết quả của nhánh đủ tồn cho nhánh thiếu tồn.

Tài liệu SAP về Posting Price Variances trình bày việc chênh lệch của vật tư V có thể đi vào tồn và phần không được tồn hỗ trợ đi vào chênh lệch giá. Xem [SAP Help — Posting Price Variances](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html).

### 5.4. Price unit: lỗi sai hệ số thường bị bỏ qua

Giả sử dữ liệu vật tư S hiển thị:

- Standard price: 12.000.000 VND.
- Price unit: 100.
- Base unit of measure: EA.

Giá chuẩn trên một EA là 12.000.000/100 = 120.000 VND. Nhận 25 EA thì giá trị tồn theo giá chuẩn là:

**25 × 12.000.000 / 100 = 3.000.000 VND.**

Nếu bỏ price unit và lấy 25 × 12.000.000, kết quả sai gấp 100 lần. Không sửa số giá trong master để chữa một phép tính đã đọc thiếu đơn vị giá.

Price unit trong dữ liệu định giá và price unit/order price unit trong PO không được coi là một trường chung. Phải quy đổi:

1. Số lượng nhập theo đơn vị của chứng từ.
2. Quan hệ chuyển đổi sang base unit của material.
3. Giá và đơn vị giá của PO.
4. Giá và price unit dùng cho định giá material.
5. Tiền tệ và quy tắc làm tròn tương ứng.

Tài liệu SAP có ví dụ WRX và BSX dùng các cơ sở đơn vị tương ứng khi PO có đơn vị khác nhau. Đây là lý do phải lưu cả đơn vị và tỷ lệ quy đổi trong bằng chứng. Xem [SAP Help — Goods Receipt Valuation for Purchase Orders when using different Units of Measure](https://help.sap.com/docs/SUPPORT_CONTENT/erpscm/3362168406.html).

### 5.5. Giá PO và giá kế toán có thể khác mà vẫn đúng

| Loại giá | Nguồn/ý nghĩa | Câu hỏi kiểm tra |
|---|---|---|
| Giá PO | Điều kiện mua với nhà cung cấp | Giá mua cho đơn vị và lượng nào, gồm thành phần nào? |
| Giá chuẩn | Dữ liệu định giá S có hiệu lực | Kỳ nào, vùng nào, price unit nào? |
| MAP | Bình quân từ giá trị và lượng theo luồng V | Trước hay sau GR/IV; có đủ tồn không? |
| Giá hóa đơn | Nghĩa vụ theo hóa đơn hợp lệ | Có đúng lượng/giá, thuế và tham chiếu không? |
| Periodic unit price | Kết quả định giá thực tế cuối kỳ khi áp dụng | Đã chạy đủ bước cuối kỳ và đang xem kỳ nào? |
| Giá bán | Điều kiện thương mại đầu ra | Không thay giá định giá tồn chỉ vì cùng vật tư |

Trong một lần nhận 100 EA của vật tư S, PO 120.000/EA và giá chuẩn 100.000/EA có thể dẫn đến GR/IR 12.000.000, tăng tồn 10.000.000 và chênh giá 2.000.000. Ba số khác nhau thể hiện ba quan hệ trong cùng giao dịch; không lấy giá PO để ghi đè giá chuẩn nhằm ép chúng bằng nhau.

## 6. Ranh giới với Material Ledger, Actual Costing và split valuation

### 6.1. Material Ledger không đồng nghĩa mọi vật tư dùng V

Trong SAP S/4HANA, Material Ledger là thành phần bắt buộc, còn Actual Costing vẫn là chức năng tùy chọn theo tài liệu SAP. Không được suy luận “có ML” thì mọi vật tư phải chuyển sang MAP hoặc mọi hệ thống đều đã chạy actual costing cuối kỳ. Xem [SAP Help — Installation: Actual Costing/Material Ledger](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/97f1d353ca9f4408e10000000a174cb4.html).

Khi đối chiếu hệ thống, ghi riêng:

- Price control hiện hành của vật tư.
- Price determination áp dụng.
- Ledger/currency/valuation view đang xem.
- Actual Costing có áp dụng cho vật tư và kỳ này không.
- Trạng thái các bước cuối kỳ và những chứng từ đánh giá lại đã phát sinh.

Các ví dụ số trong bài mô tả logic giao dịch cho một tiền tệ trước các bước Actual Costing cuối kỳ. Nếu hệ thống có thêm dòng hoặc chứng từ do cơ chế Material Ledger, cần xem tổng tác động và phân tích material price theo đúng release. Không bỏ các dòng đó để làm chứng từ giống ví dụ.

### 6.2. Giá chuẩn trong kỳ và giá thực tế cuối kỳ

Một vật tư có thể được định giá sơ bộ theo S trong kỳ và có phân tích giá thực tế cuối kỳ khi Actual Costing được áp dụng. Sự xuất hiện của periodic unit price không làm mọi phép phân tích trong kỳ phải dùng giá đó.

Ví dụ, tồn đã ghi theo S trong kỳ có chênh lệch được thu thập, sau đó quy trình cuối kỳ tính và phân bổ chi phí thực tế theo cấu hình. Khi so báo cáo trước và sau đóng kỳ, cần giải thích thời điểm, bước xử lý và chiều tiền tệ, không ghi “price control bị đổi sai” chỉ vì đang nhìn các kỳ khác nhau.

Tài liệu SAP mô tả giá chuẩn là giá định giá sơ bộ trong mô hình Actual Costing/Material Ledger và giá bình quân kỳ là kết quả của quá trình tính giá cuối kỳ. Xem [SAP Help — Price Control with and Without the Material Ledger](https://help.sap.com/docs/SAP_ERP/56f7319a9048445eb86221af73cab72b/d3f0d353ca9f4408e10000000a174cb4.html).

Bài không hướng dẫn chạy closing hoặc thay price determination để làm phép thử. Dùng dữ liệu đúng quy trình đã được cấu hình và tài khoản kiểm thử được cấp quyền.

### 6.3. Split valuation bổ sung một chiều nhận diện

Nếu có split valuation, vật tư trong cùng valuation area có thể được chia theo valuation category và valuation type. Khi đó phải đọc đúng phân đoạn trước khi so lớp định giá, price control, giá và số dư.

Ví dụ minh họa độc lập:

| Vật tư | Vùng | Valuation type giả định | Ý nghĩa |
|---|---|---|---|
| MINHHOA-SPLIT | P901 | MOI | Nhóm hàng mới |
| MINHHOA-SPLIT | P901 | TAICHE | Nhóm tái chế |

Không mặc nhiên quy định hai type phải có cùng lớp hoặc giá. Phải đọc cấu hình cho type, dữ liệu header và dữ liệu chi tiết theo mô hình đang áp dụng. Cũng không suy ra một batch quản lý logistics luôn là một valuation type riêng.

Tài liệu SAP Material Valuation tách category/type và nêu account category reference có thể được xác định từ valuation type trong trường hợp phù hợp. Vì vậy, sơ đồ “material type → tập lớp hợp lệ” ở phần vật tư không tách định giá không đủ để giải thích mọi trường hợp split. Xem [SAP Help — Material Valuation](https://help.sap.com/docs/SUPPORT_CONTENT/stools/3363506413.html).

Bộ số liệu S/V chính ở phần sau **không dùng split valuation**. Nếu môi trường chỉ có vật tư split, cần ánh xạ rõ type được dùng và xác lập lại điều kiện; không cộng số của header với số của các type rồi coi đó là tồn gấp đôi.

## 7. Bộ dữ liệu minh họa cho kiểm thử

### 7.1. Các giả định chung

Các ca được tính theo những điều kiện sau:

- Định giá theo plant.
- Công ty đào tạo C901; plant/vùng định giá P901, có P902 cho ca phạm vi riêng.
- Đơn vị cơ sở và đơn vị giao dịch của ca chính: EA.
- Tiền tệ phân tích: VND; price unit = 1 trong ca chính.
- Không có thuế, vận chuyển, chiết khấu, tỷ giá, giá âm hay tồn âm.
- Mua hàng cho tồn kho có GR định giá, không mua tiêu dùng có account assignment riêng.
- Không có split valuation hoặc special stock trong ca chính.
- Không có giao dịch khác xen giữa các bước được nêu.
- Không áp kết quả đánh giá lại Actual Costing cuối kỳ vào bảng trước closing.
- Lớp 9301 đã được cấu hình hợp lệ và các tài khoản minh họa có mapping thích hợp.
- Hai ca S và V dùng hai vật tư/bộ dữ liệu tách biệt, cùng giá trị và lượng mở đầu để so sánh.

Các giả định này làm phép tính minh bạch. Nếu một điều kiện của môi trường khác, ghi khác biệt và xây kết quả kỳ vọng phù hợp; không ghi hệ thống sai chỉ vì khác một giả định chưa đáp ứng.

### 7.2. Hai vật tư để so S và V

| Trường | Ca V | Ca S |
|---|---|---|
| Mã minh họa | MINHHOA-V | MINHHOA-S |
| Vùng định giá | P901 | P901 |
| Material type giả định | ZRAW | ZRAW |
| Valuation class | 9301 | 9301 |
| Price control | V | S |
| Price unit | 1 EA | 1 EA |
| Giá định giá ban đầu | MAP 100.000/EA | Standard price 100.000/EA |
| Lượng mở đầu | 100 EA | 100 EA |
| Giá trị mở đầu | 10.000.000 | 10.000.000 |
| PO mới | 100 EA × 120.000 = 12.000.000 | Cùng dữ liệu mua |
| Hóa đơn | 100 EA × 130.000 = 13.000.000 | Cùng dữ liệu hóa đơn |

Mỗi vật tư có một PO và hóa đơn riêng do hệ thống cấp số. Không dùng cùng một mã vật tư rồi đổi S/V giữa hai lần chạy trong khi giữ giao dịch trước; cách đó không tạo ra hai ca cùng điểm xuất phát.

Số mở đầu là điều kiện đầu vào đã được tạo và đối chiếu qua thủ tục đào tạo thích hợp. Bài không hướng dẫn sửa trực tiếp tổng giá trị trong bảng để tạo số này. Bút toán đối ứng của số dư mở đầu nằm ngoài phạm vi bảng biến động giao dịch sau đó.

### 7.3. Nhãn tài khoản dùng để đọc bút toán

| Nhãn bài | Vai trò |
|---|---|
| TK_TON_A | Tài khoản tồn kho cho nhóm 9301 theo cấu hình minh họa |
| TK_GRIR | Tài khoản trung gian nhận hàng/hóa đơn |
| TK_CHENH_GIA | Tài khoản chênh lệch giá phù hợp của ví dụ |
| TK_PHAI_TRA | Khoản phải trả nhà cung cấp, đi cùng reconciliation account thực tế |
| TK_CHI_PHI | Đối ứng xuất dùng trong ví dụ mở rộng |

Đây là nhãn giải thích, không phải tên tài khoản chuẩn SAP hoặc hướng dẫn dùng một số tài khoản kế toán cụ thể. Khi thực hành, lưu số tài khoản G/L thật và các đối tượng kế toán liên quan.

GR và hóa đơn của ca chính phải được đọc qua lịch sử PO, chứng từ vật tư và chứng từ kế toán. Nếu chỉ nhìn tổng AP mà không truy được đến vật tư và PO, chưa đủ để đánh giá valuation class hay price control.

### 7.4. Tách các nhánh độc lập

| Nhánh | Điểm xuất phát | Có cộng vào ca chính không? |
|---|---|---|
| V đủ tồn | Mở đầu 100 EA/10.000.000, nhận rồi nhận hóa đơn, không xuất xen giữa | Là ca V chính |
| S đủ tồn | Bộ riêng, cùng đầu vào nhưng price control S | So song song, không cộng vào V |
| V thiếu stock coverage | Khởi động lại từ trạng thái sau GR của V rồi xuất 180 trước IV | Không cộng với nhánh V đã xuất 50 sau IV |
| Hai plant | Dữ liệu P901 và P902 được nêu tại mốc cụ thể | Chỉ cộng cho báo cáo tổng khi cùng mốc và chiều tiền tệ |
| Price unit 100 | Dữ liệu riêng giá 12.000.000/100 EA | Không thay price unit giữa ca chính |
| Valuation class 9302 | Vật tư kiểm thử riêng cùng điều kiện còn lại | Chỉ dùng so mapping tài khoản |
| Split valuation | Dữ liệu riêng và cấu hình riêng | Không dùng trong các phép tính ca chính |

Việc tách nhánh giúp người học kiểm tra một nguyên nhân mỗi lần. Nếu trộn số liệu, MAP và các đối ứng sẽ không còn giải thích được dù từng phép nhân riêng lẻ đều đúng.

## 8. Tính ca V: nhận hàng rồi nhận hóa đơn khi đủ tồn

### 8.1. Trạng thái mở đầu

MINHHOA-V tại P901:

- Tồn 100 EA.
- Tổng giá trị 10.000.000 VND.
- Price control V.
- Price unit 1.
- MAP 100.000 VND/EA.
- Valuation class 9301.
- Chưa có giao dịch của PO kiểm thử mới.

Số dư mở đầu là điểm xuất phát, không được hạch toán lại lần nữa khi tính nhận hàng mới.

### 8.2. Nhận thêm 100 EA theo PO 120.000/EA

Giá trị mua nhận mới là 100 × 120.000 = 12.000.000.

Đối ứng mô phỏng cho ca đủ điều kiện đơn giản:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_TON_A | 12.000.000 | |
| TK_GRIR | | 12.000.000 |
| Tổng | 12.000.000 | 12.000.000 |

Sau nhận:

- Lượng = 100 + 100 = 200 EA.
- Giá trị = 10.000.000 + 12.000.000 = 22.000.000.
- MAP = 22.000.000 / 200 = 110.000/EA.
- GR/IR có phần Có 12.000.000 chờ hóa đơn đối ứng.
- Chưa ghi AP của hóa đơn này chỉ từ việc có GR.

Không lấy giá 120.000/EA của lần mua mới làm MAP cuối nếu vẫn còn 100 EA tồn cũ giá 100.000/EA. MAP phản ánh cơ sở giá trị và lượng chung trong vùng định giá của ca này.

### 8.3. Hóa đơn 100 EA với giá 130.000/EA

Hóa đơn hợp lệ có tổng 13.000.000. So với phần GR/IR theo PO, chênh giá là:

**13.000.000 − 12.000.000 = 1.000.000.**

Trong nhánh không xuất hàng và đủ stock coverage, dùng đối ứng mô phỏng:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_GRIR | 12.000.000 | |
| TK_TON_A | 1.000.000 | |
| TK_PHAI_TRA | | 13.000.000 |
| Tổng | 13.000.000 | 13.000.000 |

Hóa đơn không làm tăng lượng tồn thêm 100 EA. Nó ghi nhận nghĩa vụ và điều chỉnh giá trị liên quan, trong điều kiện của bài.

Sau hóa đơn:

- Lượng vẫn 200 EA.
- Giá trị = 22.000.000 + 1.000.000 = 23.000.000.
- MAP = 23.000.000 / 200 = 115.000/EA.
- GR/IR của PO khớp phần nhận và hóa đơn: 0 theo giá trị đang phân tích.
- AP từ hóa đơn là 13.000.000, chưa trả.
- Không có phần PRD trong mô hình số đơn giản này.

Đối chiếu giá trị toàn nguồn: 10.000.000 tồn mở đầu + 13.000.000 lần mua mới theo hóa đơn = 23.000.000 tồn cuối trước xuất. Không cộng thêm cả 12.000.000 của GR và 13.000.000 của IV vào giá trị hàng: chúng thuộc hai bước của cùng lần mua, được nối bởi GR/IR.

### 8.4. Xuất 50 EA sau khi hóa đơn đã cập nhật MAP

Bước xuất dùng này nối tiếp ca V đủ tồn, không phải nhánh stock coverage ở phần sau. Giả định nghiệp vụ xuất được định giá theo MAP hiện tại và có đối ứng TK_CHI_PHI phù hợp.

- Giá trị xuất = 50 × 115.000 = 5.750.000.
- Tồn cuối = 200 − 50 = 150 EA.
- Giá trị còn lại = 23.000.000 − 5.750.000 = 17.250.000.
- MAP vẫn là 17.250.000/150 = 115.000/EA trong điều kiện không có giao dịch khác.

| Đối ứng xuất | Nợ | Có |
|---|---:|---:|
| TK_CHI_PHI | 5.750.000 | |
| TK_TON_A | | 5.750.000 |

Tổng giá trị được giải thích: tồn cuối 17.250.000 + xuất dùng 5.750.000 = 23.000.000. AP vẫn là 13.000.000 nếu chưa có thanh toán; xuất kho không tự thanh toán nhà cung cấp.

### 8.5. Bảng diễn biến ca V

| Mốc | Lượng tồn | Tổng giá trị tồn | MAP/EA | GR/IR của PO mới | AP của IV mới |
|---|---:|---:|---:|---:|---:|
| Mở đầu | 100 | 10.000.000 | 100.000 | 0 | 0 |
| Sau GR 100 | 200 | 22.000.000 | 110.000 | Có 12.000.000 | 0 |
| Sau IV 100 | 200 | 23.000.000 | 115.000 | 0 | Có 13.000.000 |
| Sau xuất 50 | 150 | 17.250.000 | 115.000 | 0 | Có 13.000.000 |

Các số GR/IR và AP được giới hạn cho chứng từ mới của ca thử. Không dùng bảng này để khẳng định tổng tài khoản toàn công ty bằng đúng các số đó.

## 9. Tính ca S với cùng dữ liệu mua và hóa đơn

### 9.1. Trạng thái mở đầu độc lập

MINHHOA-S cũng có 100 EA và 10.000.000 tại P901 nhưng dùng:

- Price control S.
- Standard price 100.000 VND/EA.
- Price unit 1.
- Valuation class 9301.
- Không có giao dịch ca V trên vật tư này.

Nhận 100 EA theo PO giá 120.000/EA vẫn tạo cơ sở GR/IR là 12.000.000 trong giả định của bài. Tuy nhiên, tồn nhận theo giá chuẩn là 100 × 100.000 = 10.000.000. Phần chênh là 2.000.000.

### 9.2. Đối ứng nhận hàng

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_TON_A | 10.000.000 | |
| TK_CHENH_GIA | 2.000.000 | |
| TK_GRIR | | 12.000.000 |
| Tổng | 12.000.000 | 12.000.000 |

Sau nhận:

- Tồn 200 EA.
- Giá trị tồn 20.000.000.
- Giá chuẩn vẫn 100.000/EA.
- Chênh giá tăng 2.000.000 trong mô hình phân tích.
- GR/IR chờ hóa đơn Có 12.000.000.

Giá mua cao hơn chuẩn đã được giải thích bởi dòng chênh lệch. Không có 2.000.000 bị mất, cũng không có lý do đổi lớp 9301 để làm tồn bằng 22.000.000.

### 9.3. Đối ứng hóa đơn giá 130.000/EA

IV 100 EA có tổng 13.000.000, cao hơn phần GR/IR 1.000.000.

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_GRIR | 12.000.000 | |
| TK_CHENH_GIA | 1.000.000 | |
| TK_PHAI_TRA | | 13.000.000 |
| Tổng | 13.000.000 | 13.000.000 |

Sau hóa đơn:

- Tồn vẫn 200 EA.
- Giá trị tồn vẫn 20.000.000.
- Giá chuẩn vẫn 100.000/EA.
- Chênh lệch của lần mua lũy kế = 2.000.000 + 1.000.000 = 3.000.000.
- GR/IR của PO khớp về 0.
- AP 13.000.000 chưa trả.

Kiểm tra tổng nguồn: tồn mở đầu 10.000.000 + mua theo IV 13.000.000 = tồn hiện tại 20.000.000 + chênh giá 3.000.000. Đây là đối chiếu giải thích cho ca, không phải phép cộng AP vào tài sản để lập bảng cân đối.

### 9.4. Xuất 50 EA sau hóa đơn

Trong ca S chưa có thay đổi giá hoặc actual costing cuối kỳ:

- Giá trị xuất = 50 × 100.000 = 5.000.000.
- Tồn cuối 150 EA.
- Giá trị còn lại 15.000.000.
- Giá chuẩn vẫn 100.000/EA.
- Chênh giá 3.000.000 đã ghi được phân tích riêng theo cấu hình.

| Đối ứng xuất | Nợ | Có |
|---|---:|---:|
| TK_CHI_PHI | 5.000.000 | |
| TK_TON_A | | 5.000.000 |

Đối chiếu: 15.000.000 tồn + 5.000.000 xuất dùng + 3.000.000 chênh giá = 23.000.000. Không tự phân bổ 3.000.000 vào 150 EA bằng một bảng tính rồi ghi đó là giá tồn SAP hiện tại. Nếu dùng Actual Costing, kết quả phân bổ cuối kỳ phải đến từ quy trình tương ứng và bằng chứng riêng.

### 9.5. So sánh tại cùng mốc

| Chỉ tiêu | Ca V đủ tồn | Ca S |
|---|---:|---:|
| Tồn mở đầu | 100 EA / 10.000.000 | 100 EA / 10.000.000 |
| Mua nhận mới | 100 EA | 100 EA |
| PO | 12.000.000 | 12.000.000 |
| IV | 13.000.000 | 13.000.000 |
| Lượng sau IV | 200 EA | 200 EA |
| Giá trị tồn sau IV | 23.000.000 | 20.000.000 |
| Giá dùng hiện hành/EA ở mốc này | MAP 115.000 | Standard 100.000 |
| Chênh giá của lần mua trong mô hình | 0 | 3.000.000 |
| AP sau IV, chưa trả | 13.000.000 | 13.000.000 |
| Xuất 50 sau IV | 5.750.000 | 5.000.000 |
| Tồn sau xuất | 150 EA / 17.250.000 | 150 EA / 15.000.000 |

Cùng valuation area và cùng valuation class giúp cô lập tác động của price control. Sự khác biệt giá trị tồn giữa hai ca không chứng minh tài khoản đã được xác định sai. Muốn kiểm thử valuation class, dùng một ca khác giữ phương pháp giá và thay lớp hợp lệ.

## 10. Nhánh V thiếu stock coverage: xuất trước khi hóa đơn đến

### 10.1. Khởi động từ mốc sau GR

Nhánh này bắt đầu lại từ trạng thái ca V **sau GR nhưng trước IV**:

- Tồn 200 EA.
- Giá trị 22.000.000.
- MAP 110.000/EA.
- GR/IR Có 12.000.000 cho 100 EA mới nhận.
- Chưa có hóa đơn 13.000.000.
- Không thực hiện bước xuất 50 sau IV của ca trước.

Giả sử xuất dùng 180 EA trước khi nhận hóa đơn.

### 10.2. Giá trị xuất và tồn ngay trước IV

- Xuất 180 × 110.000 = 19.800.000.
- Tồn còn 20 EA.
- Giá trị tồn còn 22.000.000 − 19.800.000 = 2.200.000.
- MAP còn 110.000/EA.

Hóa đơn sau đó vẫn có 100 EA × 130.000 = 13.000.000, nên chênh giá so GR/IR là 1.000.000. Nhưng tồn chỉ còn 20 EA trong bộ số liệu này.

### 10.3. Phân bổ chênh lệch theo giả định stock coverage của ví dụ

Phần chênh lệch được lượng tồn 20 EA hỗ trợ:

**1.000.000 × 20 / 100 = 200.000.**

Phần còn lại:

**1.000.000 − 200.000 = 800.000.**

Đối ứng mô phỏng:

| Dòng | Nợ | Có |
|---|---:|---:|
| TK_GRIR | 12.000.000 | |
| TK_TON_A | 200.000 | |
| TK_CHENH_GIA | 800.000 | |
| TK_PHAI_TRA | | 13.000.000 |
| Tổng | 13.000.000 | 13.000.000 |

Sau IV:

- Lượng tồn vẫn 20 EA.
- Giá trị tồn = 2.200.000 + 200.000 = 2.400.000.
- MAP = 2.400.000/20 = 120.000/EA.
- Phần chênh giá 800.000 được theo dõi riêng trong mô hình.
- GR/IR của PO về 0; AP 13.000.000.

Đối chiếu toàn nguồn của nhánh này:

**Tồn mở đầu 10.000.000 + lần mua theo IV 13.000.000 = xuất dùng 19.800.000 + tồn cuối 2.400.000 + chênh giá 800.000.**

Hai vế đều là 23.000.000. Đây là ví dụ số đơn giản với đủ điều kiện đã nêu; trong ca có nhiều PO, đảo/trả, special stock hoặc khác thứ tự giao dịch, phải đọc cơ sở tính và chứng từ thực tế, không lấy tỷ lệ 20/100 áp cho mọi hóa đơn.

### 10.4. Điều cần rút ra từ nhánh này

Một vật tư V có phát sinh dòng PRD chưa đủ để kết luận price control bị sai. Stock coverage có thể giải thích việc chênh lệch không được vốn hóa toàn bộ vào tồn.

Ngược lại, không dùng khái niệm stock coverage làm lời giải mặc định cho mọi chênh lệch. Cần chứng minh:

1. Hóa đơn nào tạo chênh giá, lượng và giá trị bao nhiêu.
2. Lượng tồn liên quan tại thời điểm hạch toán.
3. Các lần xuất đã xảy ra trước hay sau IV.
4. Tổng giá trị trước/sau và đối ứng trên chứng từ.
5. Các giả định về đơn vị, tiền tệ, valuation area và phân đoạn.

Nếu bỏ ngày giờ và chỉ nhìn tổng nhận 200 EA trong tháng, người phân tích có thể kết luận sai rằng luôn đủ hàng để phân bổ toàn bộ 1.000.000. Thứ tự giao dịch là một phần của dữ liệu kiểm chứng.

## 11. Ca riêng cho vùng định giá và lớp định giá

### 11.1. Cùng vật tư ở P901 và P902

Tại mốc sau IV của ca V đủ tồn, chưa xuất:

| Vùng | Lượng | Giá trị | MAP/EA |
|---|---:|---:|---:|
| P901 | 200 | 23.000.000 | 115.000 |
| P902, không có giao dịch mới | 100 | 15.000.000 | 150.000 |
| Cộng báo cáo | 300 | 38.000.000 | Không thay hai MAP vùng bằng một giá chung |

Nếu báo cáo phân tích tính 38.000.000/300 ≈ 126.666,67 VND/EA, đó là tỷ số tổng hợp của báo cáo tại mốc này. Không ghi giá đó vào P901 hoặc P902 và không nói SAP đã đổi cả hai plant sang cùng MAP.

Điều kiện cộng là cùng đơn vị cơ sở, cùng tiền tệ/valuation view và cùng mốc. Nếu một cột dùng company code currency, cột kia dùng group currency, cần quy đổi hoặc trình bày tách biệt; không cộng số thuần.

Ca này không có chuyển hàng giữa hai plant. Chuyển liên plant có thể có tác động định giá và tài khoản riêng tùy nghiệp vụ, nên không được dùng kết quả “cùng nhóm tài khoản” để kết luận chuyển plant luôn không có bút toán.

### 11.2. Hai storage location của P901

Giả sử 200 EA ở P901 được phân bố S001: 120 EA, S002: 80 EA. Trong ca không split valuation và cùng cơ sở định giá, MAP được đọc ở vùng P901 là 115.000/EA.

Nếu phân tích giá trị bằng MAP để minh họa phân bổ:

- S001: 120 × 115.000 = 13.800.000.
- S002: 80 × 115.000 = 9.200.000.
- Tổng 23.000.000.

Đây là phân bổ giải thích theo giả định bài, không khẳng định tồn có thể được hạch toán riêng trên một valuation segment cho từng storage location. Cần kiểm tra loại báo cáo nếu yêu cầu giá trị theo kho con.

### 11.3. Thay lớp bằng vật tư kiểm thử khác

Để kiểm chứng 9301 và 9302, chuẩn bị hai vật tư riêng cùng vùng P901, cùng phương pháp giá, cùng giá/price unit, cùng loại giao dịch. Chỉ khác lớp định giá được chọn hợp lệ.

Kỳ vọng trong cấu hình minh họa:

- Vật tư lớp 9301 đi TK_TON_A.
- Vật tư lớp 9302 đi TK_TON_B.
- Tổng giá trị giao dịch không thay chỉ vì khác lớp, nếu mọi yếu tố giá/lượng khác đều giống nhau.
- Các dòng đối ứng khác đi theo mapping áp dụng, không tự ép đổi theo tài khoản tồn.

Nếu vẫn cùng tài khoản, kiểm tra mapping có chủ ý gom hai lớp vào một G/L hay không trước khi kết luận lỗi. Có hai lớp khác nhau không buộc doanh nghiệp phải cấu hình hai tài khoản khác nhau.

Nếu một lớp không chọn được do không thuộc tập được phép của material type hoặc valuation type đang xét, đó là lỗi điều kiện dữ liệu/cấu hình của ca. Không đổi material type của vật tư thật chỉ để chọn được lớp mong muốn.

## 12. Quy trình đọc dữ liệu vật tư trong một hệ thống SAP

### 12.1. Xác nhận môi trường và ứng dụng

Trước thao tác, ghi sản phẩm, release, client/tenant và phạm vi phân quyền. Các màn hình SAP GUI như MM03/MM02 có thể phù hợp ở một số môi trường ECC hoặc S/4HANA, trong khi triển khai khác dùng ứng dụng Fiori và các cấu hình được phát hành cho môi trường đó.

Không giả định một App ID, transaction hoặc menu nhìn thấy trong tài liệu cũ sẽ có ở mọi hệ thống. Chọn ứng dụng hiển thị material/product và valuation đã được quản trị viên xác nhận. Bắt đầu bằng chế độ chỉ đọc để phân tích; quyền sửa là phần của công việc quản trị dữ liệu có phê duyệt.

Tối thiểu cần khả năng:

- Hiển thị dữ liệu vật tư và cấp tổ chức.
- Hiển thị giá và dữ liệu định giá.
- Xem PO, lịch sử GR/IV.
- Xem chứng từ vật tư và chứng từ kế toán liên kết.
- Xem số dư/biến động tồn cùng tiêu chí tiền tệ/kỳ.
- Xem cấu hình xác định tài khoản hoặc nhận bản trích được kiểm soát từ người có quyền.
- Xem phân tích Material Ledger nếu cần giải thích các dòng bổ sung.

Một ca không có quyền xem chứng từ FI không thể kết luận đầy đủ về tài khoản chỉ từ lịch sử PO. Ghi thiếu bằng chứng và phối hợp với người có quyền, không suy đoán.

### 12.2. Đọc dữ liệu chung trước dữ liệu giá

Với một vật tư cần phân tích, ghi:

1. Mã và mô tả.
2. Material type/product type.
3. Base unit of measure.
4. Plant được chọn.
5. Company code/valuation area tương ứng.
6. Có split valuation hoặc special stock liên quan không.
7. Ngày, kỳ và tiền tệ đang xem.

Sau đó mới ghi valuation class, price control, Standard Price, MAP, Price Unit và price determination/ML theo phạm vi. Nếu các trường giá cùng tồn tại, đánh dấu trường nào phục vụ định giá hiện tại để tránh người đọc lấy nhầm.

Không chụp một phần màn hình chỉ có số giá mà cắt mất plant, đơn vị và currency. Bằng chứng như vậy khó tái hiện và dễ dùng nhầm giữa các lần so sánh.

### 12.3. Mẫu phiếu đọc dữ liệu định giá

| Trường | Giá trị thực cần điền | Nguồn/ghi chú |
|---|---|---|
| System/release/client | | |
| Thời điểm đọc, múi giờ | | |
| Material/product | | |
| Material type | | |
| Base unit | | |
| Plant | | |
| Company code | | |
| Valuation area | | |
| Valuation category/type | Không áp dụng hoặc mã thật | |
| Valuation class | | |
| Price control | S hoặc V | |
| Standard price và price unit | | |
| MAP và price unit | | |
| Currency/valuation view | | |
| Price determination/ML | Theo triển khai | |
| Kỳ hiện tại/kỳ báo cáo | | |
| Tổng lượng định giá | | |
| Tổng giá trị định giá | | |
| Giao dịch/giá có hiệu lực gần nhất liên quan | | |
| Tham chiếu chứng từ và bằng chứng | | |

Phiếu cần thể hiện số liệu là “trước GR”, “sau GR” hay “sau IV”. Nếu chỉ ghi cùng ngày mà không có mốc trạng thái, hai ảnh có thể khác vì một giao dịch hợp lệ xen giữa.

### 12.4. Đọc cấu hình tài khoản theo giao dịch cần giải thích

Giả sử câu hỏi là “vì sao GR của vật tư này vào TK_TON_B thay vì TK_TON_A?”:

1. Lấy plant và company code từ chứng từ, không từ màn hình mặc định của phiên làm việc.
2. Xác định valuation area và nhóm định giá dùng cho mapping nếu có.
3. Đọc valuation class của đúng vật tư/phân đoạn tại thời điểm liên quan.
4. Xác định transaction key của dòng cần giải thích.
5. Đọc chart of accounts và quy tắc có hiệu lực trong môi trường.
6. Kiểm tra các modifier áp dụng cho khóa đó.
7. So G/L được cấu hình với G/L trên chứng từ.
8. Kiểm tra thay đổi dữ liệu chủ hoặc cấu hình xảy ra sau chứng từ nếu số hiện tại khác lịch sử.

Trong môi trường có OBYC, đó là một bề mặt cấu hình để người có thẩm quyền phân tích automatic postings. Trong Public Edition, dùng configuration activity được hỗ trợ. Không chuyển tên transaction thành hướng dẫn bắt buộc cho mọi release.

Nếu mapping trùng nhau theo chủ ý, hai lớp khác nhau có thể cùng tài khoản. Nếu mapping thiếu, giao dịch có thể báo lỗi xác định tài khoản; phải bổ sung đúng tổ hợp, không tạo một dòng cấu hình rộng không có cơ sở chỉ để hết lỗi.

### 12.5. Đọc chứng từ theo chuỗi

Lập liên kết:

**PO → GR/chứng từ vật tư → chứng từ kế toán của GR → IV → chứng từ kế toán của IV → số dư và biến động vật tư.**

Với ca S, tìm dòng tồn, GR/IR và chênh giá. Với ca V đủ tồn, tìm dòng cập nhật tồn khi IV có chênh giá. Với ca V thiếu tồn, tìm cả phần tồn và phần chênh giá. Nếu cấu trúc chứng từ của release tách thành nhiều chứng từ, giữ liên kết và cộng đúng phạm vi liên quan.

Không kết luận từ số dòng: chứng từ thực có thể thêm chiều ledger, thuế hoặc phân tách theo cấu hình. Yêu cầu là giải thích đúng tác động kinh tế và tổng đối ứng, không buộc số dòng phải giống bảng minh họa.

### 12.6. Tách kiểm tra tổng G/L và kiểm tra từng vật tư

Một tài khoản tồn kho có thể chứa nhiều vật tư/lớp. Số dư G/L toàn tài khoản không nhất thiết bằng số dư của riêng MINHHOA-V.

Để đối chiếu đúng:

- Chọn cùng company code/ledger/currency và kỳ.
- Xác định danh sách material/valuation area trong phạm vi.
- Không cộng dữ liệu header và detail của split valuation hai lần.
- Tách chuyển kho, chuyển plant và special stock phù hợp.
- So biến động theo chứng từ trước khi so tổng.
- Giải thích các dòng chênh giá, đánh giá lại và bút toán cuối kỳ nếu có.

Một báo cáo tổng khớp có thể che sai lớp của từng vật tư nếu hai sai lệch bù nhau. Một báo cáo tổng không khớp cũng có thể chỉ do bộ lọc tiền tệ/kỳ khác. Cần kiểm tra ở cả mức chứng từ và số dư.

## 13. Tạo hoặc mở rộng dữ liệu định giá có kiểm soát

### 13.1. Phân công dữ liệu và cấu hình

| Nội dung | Chủ thể cần phối hợp |
|---|---|
| Vật tư thuộc nhóm tài khoản nào | Chủ dữ liệu nghiệp vụ và kế toán |
| Valuation class hợp lệ cho material type | Nhóm cấu hình MM/FI theo thiết kế |
| Price control và nguồn giá | Kế toán tồn kho/controlling, chủ quy trình |
| Standard cost estimate và release giá | Quy trình costing được phân quyền |
| MAP biến động bất thường | Nhóm MM/FI kiểm tra dòng giao dịch và đơn vị |
| Mapping G/L | Chủ kế toán và người cấu hình có thẩm quyền |
| Giá trị mở đầu/migration | Nhóm chuyển đổi dữ liệu và kế toán đối chiếu |
| Split valuation | Thiết kế nghiệp vụ, logistics và kế toán cùng thống nhất |

Không để người nhập material chọn valuation class chỉ dựa vào việc mã đó đứng đầu danh sách. Cũng không mặc định tất cả vật tư mua ngoài đều V và tất cả sản xuất đều S mà không xem chính sách, Actual Costing, quy trình costing và điều kiện vận hành.

Lựa chọn phải giải thích được mục tiêu quản trị: tính ổn định của giá trong kỳ, cách theo dõi chênh lệch, mức độ phức tạp của luồng sản xuất/mua và quy trình cuối kỳ. Bài hướng dẫn cơ chế để đánh giá, không thay quyết định chính sách của doanh nghiệp.

### 13.2. Khi mở rộng một vật tư sang plant mới

Việc mã vật tư đã tồn tại ở P901 không chứng minh dữ liệu accounting cho P902 đã đầy đủ. Kiểm tra:

1. Vùng định giá mới đã được xác định đúng.
2. Material type được cập nhật quantity/value theo cấu hình phù hợp.
3. Valuation class được chọn hợp lệ và phù hợp tài khoản của plant mới.
4. Price control đúng thiết kế của dữ liệu mở rộng.
5. Giá, price unit, tiền tệ và kỳ có cơ sở phê duyệt.
6. Các dữ liệu purchasing/logistics liên quan đã đủ.
7. Mapping tài khoản tồn/chênh/đối ứng đã được kiểm thử.
8. Không sao chép giá từ plant khác khi không có căn cứ nghiệp vụ.

Nếu P902 có chi phí mua khác, không ép MAP thành giống P901 chỉ để hai bảng nhìn đồng nhất. Nếu giá chuẩn phải dùng chung theo chính sách, cần quy trình phê duyệt/áp dụng nhất quán chứ không chỉ sao chép thủ công.

### 13.3. Khi dữ liệu định giá chưa tồn tại

Một vật tư không có dữ liệu kế toán ở vùng cần dùng có thể chưa đủ điều kiện cho giao dịch định giá. Phân tích trạng thái mở rộng và tính chất vật tư trước khi tạo dữ liệu.

Không tạo Accounting View cho mọi material chỉ vì một trường không xuất hiện. Vật tư không định giá, mua tiêu dùng, service hoặc cấu hình đặc thù có thể thuộc luồng khác với ca tồn kho của bài. Cần xác nhận quy trình đúng trước khi dùng bảng bút toán BSX/WRX.

Lỗi “thiếu dữ liệu” và lỗi “chọn sai lớp” là hai vấn đề khác nhau. Mỗi vấn đề cần sửa ở đúng nguồn, có ghi nhận người thực hiện và trạng thái trước/sau.

## 14. Thay đổi valuation class, price control và giá là ba việc khác nhau

### 14.1. Đổi lớp định giá

Đổi valuation class có thể làm thay đổi cách xác định tài khoản cho giao dịch về sau. Không mặc nhiên tạo một bút toán phân loại lại toàn bộ lịch sử theo lớp mới.

Trước đề xuất thay đổi, kiểm tra số dư tồn, kỳ hiện tại/trước, PO và các chứng từ/lệnh còn liên quan, split/special stock và điều kiện được hỗ trợ của sản phẩm. Tài liệu SAP Material Valuation liệt kê các điều kiện kiểm tra khi đổi lớp; không xem việc ô nhập đang cho sửa là đủ để bỏ qua các điều kiện và nghĩa vụ đối chiếu. Tham khảo nguồn [SAP Help — Material Valuation](https://help.sap.com/docs/SUPPORT_CONTENT/stools/3363506413.html) và tài liệu đúng release của dự án.

Không xuất/nhập giả hoặc đánh dấu xóa chứng từ chỉ để vượt kiểm tra đổi lớp. Nếu có yêu cầu sửa phân loại tài khoản trong hệ thống đang có tồn, chủ kế toán và nhóm triển khai phải chọn quy trình được hỗ trợ, có điểm cắt và đối chiếu rõ ràng.

Trong bài kiểm thử so lớp, dùng vật tư khác đã được chuẩn bị đúng từ đầu để tránh nhầm tác động của việc đổi lớp giữa lịch sử.

### 14.2. Đổi S sang V hoặc V sang S

Đổi indicator không đồng nghĩa nhập một giá mới tùy ý. Cần đọc điều kiện chuyển, mức giá mà hệ thống sử dụng, Material Ledger/price determination và các hạn chế của triển khai.

Tài liệu SAP về Changing the Type of Price Control phân biệt điều kiện chuyển hai chiều, gồm trường hợp split valuation header và giá chuẩn liên quan costing. Tài liệu cũng nêu thay phương pháp, nếu được thực hiện theo điều kiện của quy trình đó, không tự thay giá trị tồn vì giá hiện hành được dùng làm cơ sở mới. Xem [SAP Help — Changing the Type of Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/7f5eb6531de6b64ce10000000a174cb4.html).

Không sử dụng câu này để kết luận mọi vật tư trong mọi mô hình đều đổi được ngay. Kiểm tra đúng cấu hình và kỳ trước thao tác. Không thay S/V giữa hai ca so sánh rồi giữ nguyên lịch sử như thể đó là hai vật tư độc lập.

### 14.3. Đổi giá hoặc đánh giá lại

Đổi mức giá có thể làm đổi giá trị tồn và phát sinh chứng từ đánh giá lại theo quy trình. Đó là việc khác với thay indicator S/V.

Ví dụ số học độc lập: nếu tồn 100 EA, giá S được đổi hợp lệ từ 100.000 lên 105.000/EA, chênh giá trị theo phép tính là 100 × 5.000 = 500.000. Cần chứng từ và đối ứng được hệ thống tạo theo quy trình, không sửa cả giá và tổng giá trị thủ công trong dữ liệu kỹ thuật.

Tài liệu SAP mô tả thay giá có thể làm giá trị tồn thay đổi, trong khi debit/credit vật tư có tác động khác theo S/V và stock coverage. Xem [SAP Help — Postings Made When Revaluation Is Carried Out](https://help.sap.com/docs/SAP_ERP_SPV/c587d5cadece40a285ce9a6d4a2a4908/385fb6531de6b64ce10000000a174cb4.html).

Bài không yêu cầu chạy chức năng đổi giá. Ví dụ nhằm giúp người học đặt đúng câu hỏi khi số dư khác: đã có thay giá, đổi phương pháp hay chỉ có GR/IV?

### 14.4. Kiểm tra lịch sử và ngày hiệu lực

Dữ liệu master hiện tại không luôn giải thích trực tiếp chứng từ quá khứ. Nếu lớp, giá hoặc cấu hình đã đổi, phải xác định trạng thái tại thời điểm giao dịch.

Lưu tối thiểu:

- Giá trị trước/sau.
- Material, valuation area và type.
- Người yêu cầu, duyệt và thực hiện.
- Ngày giờ thay đổi và ngày/kỳ có hiệu lực.
- Chứng từ giá hoặc costing liên quan.
- Transport/configuration change nếu áp dụng.
- Bộ đối chiếu trước/sau và các giao dịch nằm hai phía mốc đổi.

Không “sửa hồi tố” kết luận cũ bằng cách chụp master hiện tại rồi bỏ lịch sử. Khi trả lời một sự cố, nêu rõ số liệu đang mô tả hiện tại hay tại ngày xảy ra sự cố.

## 15. Kịch bản thực hành từ dữ liệu chủ đến bút toán

### 15.1. Chuẩn bị trước khi tạo chứng từ

Dùng môi trường đào tạo được phép và tài khoản đúng vai trò. Xác nhận hai vật tư thực tương ứng MINHHOA-V và MINHHOA-S có cùng điểm xuất phát. Không tạo số dư bằng cách sửa trực tiếp bảng hoặc nhập một bút toán G/L rời rạc rồi coi đó là tồn vật tư đã đối chiếu.

Hồ sơ chuẩn bị gồm:

1. Bảng ánh xạ mã tổ chức, vật tư và nhãn tài khoản.
2. Phiếu dữ liệu định giá cho từng vật tư trước giao dịch.
3. Số lượng/giá trị mở đầu được kiểm tra từ báo cáo phù hợp.
4. Cấu hình lớp hợp lệ và mapping tài khoản có thể tra cứu.
5. Các điều kiện giả định của bài được đối chiếu với môi trường.
6. Bảng kết quả kỳ vọng theo từng bước GR/IV/xuất.
7. Cách nhận diện chứng từ do SAP cấp và nhãn tham chiếu bài.
8. Cách đóng hoặc phục hồi dữ liệu thử nếu phát sinh ngoài ý muốn.

Nếu không thể đáp ứng số mở đầu 100 EA/10.000.000, có thể xây bộ số khác phù hợp nhưng phải tính lại toàn bộ kết quả kỳ vọng trước khi chạy. Không dùng bảng chuẩn 115.000/EA để đánh giá một vật tư đã có tồn cũ khác.

### 15.2. Chạy ca V đủ tồn

- Chụp phiếu trước GR: V, 9301, P901, price unit 1, 100 EA/10.000.000.
- Tạo PO riêng 100 EA × 120.000, kiểm tra điều kiện và đơn vị trước phê duyệt.
- Ghi GR hợp lệ 100 EA, lưu số chứng từ thực.
- Đọc chứng từ kế toán GR và số dư sau GR; kỳ vọng 200 EA/22.000.000, MAP 110.000.
- Ghi IV đúng 100 EA × 130.000 theo quy trình được phép; nếu có workflow giữ hóa đơn vì chênh, hoàn tất bước hợp lệ theo thiết kế rồi ghi trạng thái rõ ràng.
- Đọc chứng từ FI và số dư sau IV; kỳ vọng 200 EA/23.000.000, MAP 115.000 trong giả định của bài.
- Xác nhận AP 13.000.000 chưa trả và GR/IR của PO đã khớp.
- Nếu chạy xuất 50 sau IV, kiểm tra giá trị xuất 5.750.000 và tồn 150 EA/17.250.000.

Kiểm soát chênh lệch hóa đơn không được bỏ qua chỉ để tạo số ví dụ. Nếu môi trường có dung sai hoặc phê duyệt riêng, ghi rõ việc “hạch toán”, “bị giữ thanh toán” và “đã trả” là các trạng thái khác nhau. Một hóa đơn đã post nhưng payment blocked vẫn là chứng từ phải trả cần đối chiếu.

### 15.3. Chạy ca S độc lập

Lặp lại dữ liệu mua trên vật tư S riêng:

- Xác nhận chuẩn 100.000/EA đang hiệu lực và tồn đầu đúng.
- GR 100: tăng tồn 10.000.000, chênh giá 2.000.000, GR/IR 12.000.000 theo mô hình.
- IV 100 giá 130.000: đối ứng GR/IR 12.000.000, chênh giá thêm 1.000.000, AP 13.000.000.
- Sau IV: 200 EA/20.000.000, chuẩn vẫn 100.000, chênh giá lũy kế 3.000.000.
- Nếu xuất 50: giá trị xuất 5.000.000, tồn 150 EA/15.000.000.

Bảo đảm không có cost estimate release, price change hoặc đóng kỳ xen giữa. Nếu có, phải phân tích thành sự kiện bổ sung thay vì ghi kết quả S “sai”.

### 15.4. Chạy nhánh V thiếu tồn

Dùng dữ liệu thử riêng hoặc khôi phục đúng điểm xuất phát theo quy trình môi trường. Sau GR 100 của V, chưa ghi IV:

1. Xác nhận 200 EA/22.000.000.
2. Xuất 180 EA theo nghiệp vụ được phép.
3. Xác nhận 20 EA/2.200.000.
4. Ghi IV 100 EA × 130.000.
5. Tìm phần tăng tồn 200.000 và chênh giá 800.000 theo kỳ vọng đơn giản.
6. Xác nhận sau IV 20 EA/2.400.000, MAP 120.000.
7. Kiểm tra tổng Nợ/Có và đối chiếu toàn nguồn của nhánh.

Không chạy nhánh này ngay sau khi ca V đã ghi IV và xuất 50 rồi tiếp tục lấy số 180 làm đầu vào. Đó là một chuỗi khác với kỳ vọng khác.

### 15.5. Kiểm thử phạm vi và mapping

Dùng ca riêng cho:

- Cùng vật tư ở P902 với dữ liệu định giá khác.
- Nhiều storage location trong P901.
- Lớp 9301/9302 trên hai vật tư có mọi điều kiện giá/lượng giống nhau.
- Price unit 100 với lượng 25 EA.
- Split valuation nếu nằm trong phạm vi dự án và đã có dữ liệu phù hợp.

Ghi rõ các ca nào chỉ đọc và các ca nào có tạo chứng từ. Chỉ đọc hai bản master không chứng minh tài khoản sẽ được xác định đúng khi post. Ngược lại, một chứng từ thành công không chứng minh toàn bộ danh sách lớp được phép đã đúng.

### 15.6. Khi ứng dụng báo timeout hoặc lỗi sau lưu

Không nhập lại GR hoặc IV ngay. Tra số chứng từ, lịch sử PO, log ứng dụng và số dư theo phạm vi để biết thao tác có commit không.

Một phản hồi thất bại ở lớp giao diện không bảo đảm không có chứng từ. Nếu đã có GR 100 mà nhập lại 100, kết quả về lượng, MAP và công nợ sẽ không còn thuộc ca chuẩn. Ghi chứng từ phát sinh ngoài dự kiến và xử lý đúng quy trình; không xóa bằng chứng rồi tiếp tục so với bảng cũ.

## 16. Ma trận kiểm thử và bằng chứng cần thu

| Mã ca | Mục đích | Điều kiện/hành động | Kết quả kỳ vọng | Bằng chứng chính |
|---|---|---|---|---|
| VAL-01 | Xác định vùng | Đọc tổ chức và material tại P901 | Đúng valuation area theo mô hình hiện hữu | Bảng ánh xạ và dữ liệu đã lưu |
| VAL-02 | Phân biệt storage location | Đọc S001/S002 trong P901 | Không tự có hai giá S/V chỉ do kho con khác | Phiếu dữ liệu và phạm vi báo cáo |
| VAL-03 | Hai plant riêng | Đọc P901 và P902 | Số lượng, giá trị và giá riêng được giải thích | Hai phiếu cùng mốc/tiền tệ |
| VAL-04 | Lớp hợp lệ | Kiểm tra material type và tập lớp | Lớp chọn thuộc tập được phép | Cấu hình và master đã lưu |
| VAL-05 | Mapping lớp 9301 | Giao dịch vật tư A theo điều kiện chuẩn | Tài khoản theo mapping đã phê duyệt | Khóa mapping và dòng FI |
| VAL-06 | Mapping lớp 9302 | Ca riêng giữ các điều kiện khác | Tài khoản theo mapping lớp B, không ép phải khác nếu thiết kế gom | Dữ liệu đầu vào và FI |
| VAL-07 | Price unit | Giá 12.000.000/100 EA, nhận 25 EA theo S | Giá trị tồn 3.000.000 | Giá/price unit, đơn vị, lượng và FI |
| VAL-08 | V sau GR | 100EA/10m đầu, GR100@120k | 200EA/22m, MAP110k | Master trước/sau, GR và FI |
| VAL-09 | V sau IV đủ tồn | IV100@130k, chưa xuất | 200EA/23m, MAP115k, AP13m | IV, FI, material value |
| VAL-10 | S sau GR | Chuẩn100k, GR100@120k | Tồn tăng10m, PRD2m, WRX12m | Master S, GR và FI |
| VAL-11 | S sau IV | IV100@130k | Tồn20m, PRD tổng3m, AP13m | IV, FI và giá chuẩn |
| VAL-12 | Xuất sau IV | Ca riêng V/S xuất50 | V5,75m; S5m theo giả định | Chứng từ xuất và số dư |
| VAL-13 | V thiếu tồn | Sau GR xuất180 trước IV | Tồn sau IV20EA/2,4m, PRD0,8m | Thứ tự giao dịch và FI |
| VAL-14 | Thiếu mapping | Ca âm trong sandbox có kế hoạch | Không chấp nhận tài khoản ngoài mapping; lỗi được ghi đúng | Thông báo và kiểm tra có/không chứng từ |
| VAL-15 | Lớp không hợp lệ | Chọn lớp ngoài tập cho phép trong ca âm được phép | Không lưu dữ liệu không hợp lệ theo thiết kế | Material type, lớp và phản hồi |
| VAL-16 | Đọc đúng kỳ | So dữ liệu trước/sau price/period event | Không nhầm giá hiện tại với lịch sử | Kỳ, ngày hiệu lực, chứng từ giá |
| VAL-17 | ML/Actual Costing | Đọc chỉ báo và trạng thái closing | Không đồng nhất ML với V hoặc closing đã hoàn tất | Dữ liệu ML, price determination và kỳ |
| VAL-18 | Phân đoạn split | Ca riêng có type | Không nhầm header/type hoặc cộng đôi | Khóa phân đoạn và báo cáo chi tiết |
| VAL-19 | Đối chiếu G/L | Cùng ledger/currency/kỳ và scope | Biến động chứng từ giải thích được số dư | Danh sách chứng từ và bảng đối chiếu |
| VAL-20 | Phân quyền thay đổi | Người đọc dữ liệu thử quyền theo vai trò | Không tự sửa giá/lớp trái thẩm quyền | Vai trò, kết quả và log khi có |

“PASS” cần đi kèm dữ liệu thực, không chỉ bảng kỳ vọng. Dùng “BLOCKED” khi thiếu dữ liệu/quyền để chạy; dùng “FAIL” khi hành vi thực tế trái thiết kế đã được xác nhận. Không ghi “không áp dụng” cho một kênh hoặc phân đoạn có sử dụng chỉ vì khó truy bằng chứng.

Ca âm thiếu mapping hoặc lớp không hợp lệ chỉ thực hiện trong phạm vi sandbox đã được phép và có cách kiểm soát tác động. Không làm hỏng cấu hình đang dùng chung chỉ để tạo lỗi trong bài học.

### 16.1. Mẫu bản ghi một ca

| Trường | Ví dụ cách ghi |
|---|---|
| Mã ca | VAL-09 |
| Mục tiêu | IV chênh giá của vật tư V đủ tồn |
| Môi trường | Ghi system/release/client thực |
| Người thực hiện | Tài khoản và vai trò thực |
| Dữ liệu master | Material, valuation area, type, class, V, price unit |
| Mốc trước | 200EA/22m, MAP110k; GR/IR Có12m |
| Đầu vào | IV100EA@130k, số tham chiếu thật |
| Điểm thực thi | Check, post và trạng thái workflow liên quan |
| Kết quả thực | Ghi số thật, không chép mặc định từ kỳ vọng |
| Chứng từ | Số vật tư/IV/FI, năm, dòng và log |
| Mốc sau | Lượng, giá trị, MAP, GR/IR, AP |
| Sai lệch | Mức chênh, nguyên nhân đã chứng minh hoặc còn mở |
| Kết luận | PASS/FAIL/BLOCKED, người xử lý tiếp |

### 16.2. Bằng chứng đủ để người khác tái hiện

Một bộ bằng chứng tốt cho phép người khác trả lời:

- Đang xem đúng material và vùng định giá nào?
- Dữ liệu trước giao dịch là gì?
- Có thay đổi giá/lớp/phương pháp xen giữa không?
- PO và IV dùng đơn vị/price unit nào?
- Giao dịch nào tạo lượng và giao dịch nào chỉ làm đổi giá trị?
- Tài khoản được xác định từ những khóa nào?
- Chênh giá đi đâu và tổng Nợ/Có có cân không?
- Đang xem số trước hay sau closing?
- Những ca nào còn chưa chạy?

Không cần lưu thông tin nhạy cảm không phục vụ bài. Có thể che dữ liệu ngân hàng hoặc thông tin cá nhân ngoài phạm vi nhưng giữ mã chứng từ/đối tượng cần đối chiếu theo quy tắc của môi trường.

## 17. Chẩn đoán sai lệch theo nguyên nhân có thể kiểm chứng

| Hiện tượng | Kiểm tra đầu tiên | Cách phân tích tiếp |
|---|---|---|
| Cùng material nhưng thấy hai giá | Plant/valuation area/type/kỳ/currency có giống không | Tách từng phân đoạn, đọc lịch sử giao dịch |
| Giá chênh gấp10/100/1.000 | Price unit, đơn vị cơ sở, PO price unit và tỷ lệ quy đổi | Tính lại trên cùng đơn vị, kiểm tra làm tròn |
| V sau GR không bằng giá PO mới | Có tồn cũ và giá trị mở đầu không | Tính bình quân có trọng số |
| V sau IV có PRD | Lượng tồn tại thời điểm IV và luồng xuất trước đó | Phân tích stock coverage và chứng từ liên quan |
| S nhận giá120k nhưng tồn chỉ100k/EA | Chuẩn hiện hành và PRD có đúng không | Đối chiếu tồn + chênh = GR/IR theo phạm vi |
| S tự đổi giá theo cảm nhận người dùng | Có price change, release costing hoặc nhìn sai kỳ không | Đọc log/thời điểm và giá có hiệu lực |
| Đã IV mà lượng tồn tăng thêm | Có GR khác/nhập trùng hoặc báo cáo cộng sai không | Truy chứng từ lượng; IV của ca chuẩn không tạo thêm100EA |
| Hai lớp vẫn cùng tài khoản | Mapping có chủ ý dùng cùng G/L không | Kiểm tra quy tắc áp dụng trước khi kết luận sai |
| Lớp không có trong danh sách | Material type, account category reference, valuation type | Phân biệt thiếu cấu hình và chọn sai phân đoạn |
| Không có Accounting View cần thiết | Tính chất material và mức mở rộng | Xác định luồng tồn kho hay tiêu dùng/non-valuated |
| GR báo thiếu tài khoản | Chart, transaction key, grouping, lớp và modifier | Bổ sung đúng tổ hợp qua thay đổi được duyệt |
| Material value khác G/L tổng | Scope material, company/ledger/currency/kỳ | So từng biến động và các bút toán ngoài phạm vi |
| Giá trị âm hoặc MAP bất thường | Tồn âm, thứ tự hóa đơn/GR, đảo trả, đơn vị, chênh giá lớn | Tái dựng dòng thời gian, không sửa giá để che nguồn lỗi |
| Báo cáo theo kho con có giá khác nhau | Cột là giá gốc hay giá tính/phân bổ | Đọc logic báo cáo và nguồn dữ liệu |
| Sau đóng kỳ số liệu khác | Trạng thái Actual Costing và chứng từ revaluation | So cùng thời điểm trước/sau và giải thích bước cuối kỳ |
| Tài khoản hiện tại không giống chứng từ cũ | Lớp hoặc mapping đã đổi sau khi post không | Đọc lịch sử, không dùng master hiện tại để sửa giải thích quá khứ |

### 17.1. Thứ tự phân tích một sự cố

Thực hiện theo thứ tự giúp tránh sửa sai chỗ:

1. **Chốt phạm vi:** material, area/type, company code, currency, kỳ.
2. **Chốt mốc:** giao dịch nào, trước/sau bước nào, thời điểm thực.
3. **Đọc master:** class, S/V, giá, price unit và các chỉ báo liên quan.
4. **Đọc lượng:** tồn đầu, nhận, xuất, đảo/trả.
5. **Đọc giá trị:** tồn đầu, GR, IV, chênh lệch, đánh giá lại.
6. **Đọc mapping:** khóa nào dẫn đến G/L nào.
7. **So kỳ vọng:** dựa trên điều kiện thực, không ép về ví dụ.
8. **Chọn nơi sửa:** dữ liệu chủ, chứng từ, cấu hình hay báo cáo.
9. **Xác minh phạm vi ảnh hưởng:** một material/plant hay nhiều đối tượng.
10. **Kiểm thử sửa:** dữ liệu và chứng từ có thể tái hiện, lưu kết quả.

Không bắt đầu bằng “đổi V thành S” hoặc “đổi class sang mã khác” chỉ vì một bút toán khó giải thích. Đó là thay đổi phương pháp/phân loại, có thể làm phát sinh thêm vấn đề và che nguyên nhân gốc.

### 17.2. Ví dụ báo lỗi đủ rõ

Thay vì ghi:

> Giá vật tư bị sai.

Hãy ghi:

> MINHHOA-V tại P901, không split, V, price unit1, VND. Trước IV tồn20EA/2.200.000 sau GR100@120k và xuất180. IV100@130k tạo AP13.000.000, tăng tồn200.000 và PRD800.000; tồn sau IV20EA/2.400.000. Cần xác nhận kết quả phù hợp stock coverage trong release đang dùng.

Mô tả thứ hai cung cấp dữ liệu để kiểm tra. Nó không kết luận sai trước khi xem điều kiện; cũng không chỉ dẫn chỉnh giá trực tiếp.

Nếu có kết quả trái kỳ vọng, thêm số chứng từ và giá trị thực khác ở đâu. Một lỗi định lượng rõ ràng giúp người phụ trách MM/FI kiểm tra nhanh hơn một ảnh không có plant hoặc một kết luận chung “SAP tính sai”.

## 18. Bài tập tự giải

Các bài dưới đây dùng dữ liệu đã nêu; không cộng số dư giữa hai vật tư S/V hoặc giữa các nhánh độc lập.

### Bài 1 — Phân biệt ba trường

Một người dùng nói: “Valuation class cho biết vật tư đang ở kho nào, còn valuation area chọn tài khoản tồn kho. Nếu dùng cùng class thì chắc cùng giá.”

Hãy sửa phát biểu này. Với một material tại P901, nêu tối thiểu sáu dữ liệu cần đọc để phân tích giá trị nhận hàng.

### Bài 2 — Hai plant, nhiều storage location

Vật tư MINHHOA-V có:

- P901: 200 EA, tổng giá trị 23.000.000.
- P902: 100 EA, tổng giá trị 15.000.000.
- Trong P901, S001 có 120 EA và S002 có 80 EA.

Theo giả định định giá theo plant, hãy tính MAP từng plant. Có được ghi một giá 126.666,67 vào cả hai plant vì tỷ số tổng công ty bằng số đó không? Có được kết luận S001 và S002 có hai valuation area riêng không?

### Bài 3 — Price unit 100

Vật tư dùng S, Standard Price là 12.000.000 VND cho price unit100 EA. Nhận25 EA.

Hãy tính giá chuẩn trên một EA và giá trị tồn nhận. Nếu ai đó tính 300.000.000, họ đã bỏ sót gì?

### Bài 4 — V đủ tồn

Mở đầu100 EA,10.000.000; GR100 EA giá120.000; IV100 EA giá130.000; chưa xuất.

Hãy tính:

1. Tồn và MAP sau GR.
2. Chênh lệch tại IV.
3. Tồn và MAP sau IV.
4. GR/IR của PO mới sau khi khớp GR–IV.
5. AP của hóa đơn chưa trả.

### Bài 5 — S cùng đầu vào

Mở đầu100 EA,10.000.000; chuẩn100.000/EA; GR100 giá120.000; IV100 giá130.000.

Hãy lập đối ứng mô phỏng cho GR và IV, nêu giá trị tồn sau IV và chênh giá lũy kế. Vì sao tồn không bằng23.000.000?

### Bài 6 — Xuất sau hóa đơn

Từ mốc sau IV của ca V và S đủ tồn, xuất50 EA ở mỗi vật tư.

Hãy tính giá trị xuất, lượng và giá trị tồn cuối từng ca. Chênh lệch này có chứng minh hai valuation class khác nhau không?

### Bài 7 — V thiếu stock coverage

Đây là nhánh riêng. Sau GR của V có200 EA/22.000.000; xuất180 EA trước IV. IV100 EA giá130.000, chênh so GR/IR là1.000.000.

Hãy tính:

- Giá trị xuất và tồn trước IV.
- Phần chênh vào tồn và phần chênh vào PRD theo điều kiện của ví dụ.
- Tồn và MAP sau IV.
- Phép đối chiếu tổng giá trị nguồn của nhánh.

### Bài 8 — Valuation class và mapping

Hai vật tư cùng P901, cùng V, cùng lượng và giá; một dùng9301, một dùng9302. Khi post GR, cả hai đều vào TK_TON_A.

Có đủ căn cứ kết luận lỗi không? Cần đọc những yếu tố cấu hình và dữ liệu nào? Nếu chủ kế toán muốn chúng đi hai tài khoản khác nhau, thay price control có giải quyết đúng yêu cầu không?

### Bài 9 — Dữ liệu hiện tại và lịch sử

Chứng từ GR tháng trước đi TK_TON_A. Master hiện tại của vật tư hiển thị lớp9302 và mapping9302 hiện đi TK_TON_B. Nhân viên kết luận chứng từ GR cũ sai.

Hãy nêu các bằng chứng cần thêm trước khi kết luận. Việc đổi lớp hiện tại có tự làm chứng từ cũ chuyển tài khoản không?

### Bài 10 — Material Ledger

Một thành viên dự án nói: “SAP S/4HANA có Material Ledger nên tất cả vật tư đã dùng V, và không cần phân biệt giá chuẩn trong kỳ với actual costing cuối kỳ.”

Hãy đánh giá phát biểu. Cần đọc những chỉ báo và trạng thái nào để biết vật tư đang được định giá như thế nào?

### Bài 11 — Sửa lỗi nhanh

GR báo lỗi xác định tài khoản. Người nhập đề nghị đổi valuation class sang một mã khác vì mã đó post được.

Hãy xây thứ tự kiểm tra và nêu điều kiện để đề xuất sửa lớp dữ liệu chủ thay vì sửa mapping. Có nên tạo một dòng mapping rộng chỉ để lỗi biến mất không?

### Bài 12 — Thay phương pháp và thay giá

Vật tư có100 EA. Có ba yêu cầu:

1. Đổi mô hình tổ chức từ plant-level valuation sang mô hình khác.
2. Chuyển indicator S/V.
3. Đổi giá chuẩn từ100.000 lên105.000/EA.

Hãy phân loại mỗi yêu cầu và chỉ ra vì sao không coi chúng là một thao tác “đổi giá vật tư”. Với yêu cầu3, chênh giá trị số học của tồn100 EA là bao nhiêu trước khi xét quy trình cụ thể?

## 19. Gợi ý đáp án và tự đối chiếu

### Đáp án 1

Valuation area xác định phạm vi tổ chức thực hiện định giá. Valuation class là yếu tố phân nhóm phục vụ xác định tài khoản. Price control quyết định cơ sở S/V và cách xử lý chênh lệch. Cùng lớp không đủ để kết luận cùng giá, cũng không đủ xác định tài khoản cho mọi loại nghiệp vụ.

Dữ liệu cần đọc gồm material, plant/valuation area, valuation type nếu có, class, S/V, giá có hiệu lực, price unit, đơn vị cơ sở, currency, kỳ và trạng thái/giá trị trước giao dịch. Nếu phân tích GR, bổ sung lượng, giá/price unit PO và loại giao dịch.

### Đáp án 2

P901:23.000.000/200 =115.000/EA. P902:15.000.000/100 =150.000/EA.

Tỷ số tổng38.000.000/300 ≈126.666,67 là chỉ tiêu phân tích tổng hợp tại cùng mốc/tiền tệ; không thay hai MAP vùng. S001/S002 không tự là hai valuation area chỉ vì có lượng riêng. Trong giả định bài, chúng thuộc cùng P901 và cùng cơ sở định giá.

Có thể tính phân bổ minh họa S00113.800.000, S0029.200.000 theo115.000/EA, nhưng phải phân biệt giá trị phân bổ báo cáo với dữ liệu định giá riêng.

### Đáp án 3

Giá trên một EA =12.000.000/100 =120.000. Giá trị nhận25 EA =25 ×120.000 =3.000.000.

Kết quả300.000.000 đã nhân trực tiếp25 với12.000.000 mà bỏ chia price unit100. Cần xác nhận đơn vị cơ sở EA và không nhầm price unit vật tư với price unit PO.

### Đáp án 4

Sau GR: lượng200 EA, giá trị22.000.000, MAP110.000.

IV có tổng13.000.000, chênh1.000.000 so GR/IR12.000.000. Nhánh đủ tồn phân bổ chênh vào tồn theo ví dụ, nên sau IV có200 EA/23.000.000, MAP115.000. GR/IR của PO mới về0; AP13.000.000 chưa trả.

IV không tăng lượng thêm100 EA. Không cộng12.000.000 và13.000.000 như hai lần mua độc lập.

### Đáp án 5

GR: Nợ tồn10.000.000, Nợ chênh giá2.000.000, Có GR/IR12.000.000.

IV: Nợ GR/IR12.000.000, Nợ chênh giá1.000.000, Có phải trả13.000.000.

Sau IV tồn200 EA/20.000.000 theo chuẩn100.000. Chênh lũy kế3.000.000. Tồn không bằng23.000.000 vì S chưa được thay giá/đánh giá lại và phần khác giá chuẩn đang được phân tích riêng.

Đối chiếu:10.000.000 mở đầu +13.000.000 mua =20.000.000 tồn +3.000.000 chênh giá.

### Đáp án 6

V: xuất50 ×115.000 =5.750.000; còn150 EA/17.250.000.

S: xuất50 ×100.000 =5.000.000; còn150 EA/15.000.000.

Hai ca dùng cùng lớp9301 trong giả định. Chênh lệch đến từ phương pháp và mức giá định giá hiện hành, không chứng minh class khác nhau. Cần nhìn master và mapping để phân tích lớp.

### Đáp án 7

Trước IV: xuất180 ×110.000 =19.800.000; còn20 EA/2.200.000.

Chênh vào tồn =1.000.000 ×20/100 =200.000. Chênh vào PRD =800.000. Sau IV còn20 EA/2.400.000, MAP120.000. GR/IR về0; AP13.000.000.

Đối chiếu:10.000.000 +13.000.000 =19.800.000 +2.400.000 +800.000 =23.000.000.

Không lấy số xuất50 sau IV của nhánh chính cộng vào nhánh này. Dòng thời gian phải đúng “xuất180 trước IV”.

### Đáp án 8

Chưa đủ căn cứ kết luận lỗi. Hai lớp có thể được mapping chủ ý vào cùng một G/L. Cần đọc chart of accounts, transaction key, valuation grouping, valuation class và modifier áp dụng, cùng cấu hình có hiệu lực.

Nếu yêu cầu được phê duyệt là hai nhóm đi hai tài khoản khác nhau, đánh giá mapping/class theo thiết kế. Đổi S/V làm thay cơ chế định giá, không phải cách đúng để chọn lại tài khoản tồn kho.

### Đáp án 9

Cần lịch sử lớp tại thời điểm GR, lịch sử cấu hình/mapping, plant/valuation area/type, company code/chart, transaction key, ngày hạch toán và số dòng FI. Master hiện tại không đủ mô tả quá khứ.

Đổi lớp không tự viết lại chứng từ kế toán đã hạch toán. Nếu có lỗi lịch sử thật, xử lý bằng quy trình điều chỉnh được phê duyệt, giữ liên kết và đối chiếu; không sửa trực tiếp chứng từ hoặc bảng kỹ thuật.

### Đáp án 10

Phát biểu sai. Material Ledger bắt buộc trong SAP S/4HANA không đồng nghĩa mọi vật tư dùng V; Actual Costing vẫn là chức năng tùy chọn. Giá chuẩn trong kỳ và giá tính cuối kỳ thuộc các mốc/quy trình cần phân biệt.

Đọc price control, price determination, phạm vi ML, currency/valuation view, kỳ đang xem, việc áp dụng Actual Costing và trạng thái closing. Không kết luận đã có giá cuối kỳ chỉ vì hệ thống có ML.

### Đáp án 11

Chốt material/area/type và nghiệp vụ; đọc class thực; xác định chart, transaction key, grouping và modifier; so mapping với thiết kế tài khoản. Phân tích xem dữ liệu chủ sai phân loại hay mapping thiếu/sai.

Chỉ đề xuất đổi lớp khi có căn cứ vật tư đang bị phân loại sai và đã đánh giá điều kiện thay đổi, số dư/chứng từ, tác động lịch sử. Nếu lớp đúng mà mapping thiếu, xử lý mapping theo quy trình cấu hình. Không dùng mã khác chỉ vì mã đó chạy được và không mở mapping rộng thiếu cơ sở.

### Đáp án 12

Yêu cầu1 là thay đổi mô hình tổ chức/định giá, có thể cần thiết kế và chuyển đổi dữ liệu. Yêu cầu2 là thay phương pháp price control theo điều kiện hỗ trợ. Yêu cầu3 là thay mức giá có thể tạo tác động đánh giá lại.

Ba việc có phạm vi và điều kiện khác nhau. Chênh số học của yêu cầu3 là100 ×(105.000 −100.000) =500.000. Cần quy trình có thẩm quyền và chứng từ hệ thống; không tự cộng500.000 vào bảng tổng giá trị hoặc coi việc chuyển S/V đồng nghĩa tạo khoản này.

## 20. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành khi có thể trình bày một bộ kết quả tự chứa:

1. Xác định được vùng định giá thực và phân biệt với plant/kho con theo mô hình đang dùng.
2. Đọc đúng lớp định giá, S/V, giá, price unit, đơn vị, tiền tệ và kỳ.
3. Giải thích tập lớp hợp lệ qua quan hệ cấu hình phù hợp và lựa chọn nghiệp vụ.
4. Truy được G/L của chứng từ từ các khóa xác định tài khoản áp dụng.
5. Tính và đối chiếu hai ca S/V ở từng mốc, không cộng dồn các nhánh độc lập.
6. Giải thích trường hợp V có PRD bằng dữ liệu stock coverage thay vì phỏng đoán.
7. Phân biệt GR, IV, xuất kho và thanh toán theo tác động lượng/giá trị/công nợ.
8. Nhận biết phạm vi Material Ledger và Actual Costing trong kết quả đang xem.
9. Nêu đúng nơi cần sửa khi có sai lệch: master, mapping, chứng từ hay bộ lọc báo cáo.
10. Lưu bằng chứng thực thi, phần chưa chạy và các khác biệt so với giả định.

Một kết luận mẫu sau khi có kết quả thực có thể viết:

> Vật tư [mã] tại vùng [mã/type], kỳ [kỳ], currency [mã] dùng class [mã], price control [S/V], price unit [số]. Trước giao dịch có [lượng/giá trị]. Chứng từ [số] làm [biến động lượng/giá trị], đi các tài khoản [G/L] theo [khóa mapping]. Kết quả sau giao dịch [số liệu] [khớp/không khớp] kỳ vọng đã xác lập. Sai lệch còn mở hoặc giả định khác: [nêu rõ].

Không dùng mẫu này để ghi PASS khi chưa kiểm tra chứng từ thật. Hoàn thành nội dung học tập khác với phê duyệt một thay đổi cấu hình cho sản xuất; kết quả kiểm thử cần đi theo quy trình nghiệm thu của tổ chức.

## 21. Tài liệu tham khảo

Chọn tài liệu đúng sản phẩm và release khi đối chiếu. Các số liệu, mã và nhãn tài khoản minh họa của bài được đặt riêng cho học tập, không lấy từ dữ liệu doanh nghiệp trong nguồn SAP.

- [SAP Help — Valuation Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/585eb6531de6b64ce10000000a174cb4.html): cấu trúc và các thành phần của định giá vật tư.
- [SAP Learning — Setting Up Account Determination](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b): các yếu tố ảnh hưởng xác định tài khoản trong S/4HANA Cloud Public Edition.
- [SAP Help — Configuration for Product Master Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/12bab35139d44796a36d52717c4b1a48.html): quan hệ product type, account category reference và lớp được phép.
- [SAP Help — Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/6a5eb6531de6b64ce10000000a174cb4.html): S/V, giá chuẩn và MAP.
- [SAP Help — Posting Price Variances](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html): xử lý chênh lệch theo phương pháp giá và stock coverage.
- [SAP Help — Goods Receipt Valuation for Purchase Orders when using different Units of Measure](https://help.sap.com/docs/SUPPORT_CONTENT/erpscm/3362168406.html): cơ sở đơn vị trong tính giá trị nhận hàng.
- [SAP Help — Installation: Actual Costing/Material Ledger](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/97f1d353ca9f4408e10000000a174cb4.html): phân biệt phạm vi ML và Actual Costing.
- [SAP Help — Price Control with and Without the Material Ledger](https://help.sap.com/docs/SAP_ERP/56f7319a9048445eb86221af73cab72b/d3f0d353ca9f4408e10000000a174cb4.html): đọc thêm quan hệ giá chuẩn, bình quân và tính giá cuối kỳ.
- [SAP Help — Material Valuation](https://help.sap.com/docs/SUPPORT_CONTENT/stools/3363506413.html): category/type, account category reference và điều kiện thay đổi dữ liệu định giá.
- [SAP Help — Changing the Type of Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/7f5eb6531de6b64ce10000000a174cb4.html): điều kiện và tác động của thay S/V.
- [SAP Help — Postings Made When Revaluation Is Carried Out](https://help.sap.com/docs/SAP_ERP_SPV/c587d5cadece40a285ce9a6d4a2a4908/385fb6531de6b64ce10000000a174cb4.html): phân biệt thay giá với debit/credit vật tư và đối ứng.

Khi chuyển ví dụ thành kịch bản dự án, giữ nguyên cấu trúc bằng chứng nhưng thay các mã đào tạo bằng dữ liệu đã được phê duyệt. Mọi kết luận về tài khoản hoặc giá cần chỉ ra đúng vùng, phân đoạn, kỳ và chứng từ để người khác kiểm tra lại được.
