# Phân biệt quy trình đầu cuối với chức năng riêng của từng phân hệ SAP

## Mục tiêu học tập

Trong SAP Functional, người tư vấn vừa cần hiểu sâu chức năng của từng phân hệ, vừa phải kiểm chứng rằng các chức năng ấy phối hợp để tạo ra kết quả nghiệp vụ đúng. Một đơn mua hàng được lưu thành công chưa chứng minh rằng doanh nghiệp đã mua đúng hàng, nhận đủ hàng, ghi nhận đúng công nợ và thanh toán đúng nhà cung cấp.

Sau bài học, bạn có thể:

- Phân biệt quy trình đầu cuối, phân hệ, chức năng, bước xử lý và chứng từ.
- Xác định điểm bắt đầu, điểm kết thúc và các điểm bàn giao giữa tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics.
- Theo dõi cùng một sự kiện qua dữ liệu chủ, chứng từ nghiệp vụ và bút toán.
- Chọn phạm vi kiểm thử phù hợp và khoanh vùng nguyên nhân khi từng bước chạy được nhưng kết quả chung sai.

Các ví dụ dùng mô hình SAP ERP/SAP S/4HANA ở mức khái niệm nghiệp vụ. Tên ứng dụng, giao dịch, khả năng triển khai và cách tổ chức màn hình phụ thuộc hệ thống cụ thể; bài không giả định rằng mọi hệ thống dùng cùng một giao diện hay cùng cấu hình.

## 1. Hai góc nhìn đối với cùng một nghiệp vụ

### 1.1. Quy trình đầu cuối trả lời doanh nghiệp đạt kết quả gì

**Quy trình đầu cuối**, hay end-to-end process, là chuỗi hoạt động có liên hệ nhân quả, bắt đầu từ một nhu cầu hoặc sự kiện và kết thúc bằng một kết quả nghiệp vụ được xác định. Chuỗi này thường đi qua nhiều vai trò và nhiều phân hệ.

Ví dụ, với mua hàng, doanh nghiệp có thể xác định phạm vi từ nhu cầu mua đã được ghi nhận đến khi nhận hàng, ghi nhận hóa đơn và hoàn tất nghĩa vụ thanh toán. Điểm kết thúc phải rõ: đã hạch toán thanh toán, đã gửi lệnh ngân hàng, hay đã đối chiếu giao dịch thực tế trên sao kê là những trạng thái khác nhau.

SAP mô tả hoạt động mua hàng, sản xuất, bán hàng, tài chính và kiểm soát chi phí như các hoạt động có giao diện, phụ thuộc và điểm tích hợp với nhau. Vì vậy, phân tích một quy trình cần đi qua các điểm bàn giao giữa những hoạt động ấy. [SAP Learning — Mapping SAP Solutions to Business Processes](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/mapping-sap-solutions-to-the-business-processes-of-the-bike-company_c0bb34e5-c78e-4629-a112-a4abfb252642).

### 1.2. Chức năng phân hệ trả lời hệ thống xử lý từng phần thế nào

**Phân hệ** là cách nhóm năng lực nghiệp vụ và trách nhiệm chức năng trong SAP. **Chức năng** là khả năng cụ thể như tạo đơn mua hàng, xác định giá bán, ghi nhận nhập kho, kiểm tra hóa đơn hoặc phân bổ chi phí.

Một **bước quy trình** là một hoạt động tại vị trí cụ thể trong chuỗi, chẳng hạn “kế toán kiểm tra hóa đơn của lần nhận hàng này”. Bước đó sử dụng chức năng kiểm tra hóa đơn nhưng còn có đầu vào, điều kiện, người thực hiện, tham chiếu và kết quả bàn giao riêng.

Một **chứng từ** ghi nhận yêu cầu, cam kết hoặc sự kiện đã xử lý. Chứng từ không đồng nghĩa với toàn bộ quy trình. Một đơn mua có thể dẫn tới nhiều lần nhập kho, nhiều hóa đơn và nhiều khoản thanh toán.

| Tiêu chí | Góc nhìn quy trình đầu cuối | Góc nhìn chức năng của phân hệ |
|---|---|---|
| Câu hỏi chính | Kết quả kinh doanh đã hoàn thành đúng chưa? | Chức năng này xử lý đúng quy tắc chưa? |
| Đơn vị phân tích | Chuỗi sự kiện và các điểm bàn giao | Một khả năng hoặc nhóm xử lý chuyên môn |
| Phạm vi dữ liệu | Liên kết xuyên suốt giữa nhiều đối tượng, chứng từ và bút toán | Dữ liệu cần thiết cho chức năng đang xét |
| Ví dụ | Từ nhu cầu mua đến thanh toán, đối chiếu công nợ | Tạo đơn mua, kiểm tra dung sai hóa đơn |
| Tiêu chí thành công | Hàng, tiền, công nợ và trạng thái quy trình nhất quán | Đầu ra của chức năng đáp ứng quy tắc được thiết kế |
| Người phối hợp | Chủ quy trình và các nhóm liên quan | Chuyên gia chức năng và người dùng phụ trách bước |
| Rủi ro nếu chỉ nhìn một phía | Sơ đồ tổng thể thiếu chi tiết để thực thi | Mỗi chức năng đúng nhưng kết quả liên phân hệ sai |

Hai góc nhìn bổ sung cho nhau. Tư vấn functional cần chuyển được yêu cầu kết quả thành quy tắc cụ thể, rồi chứng minh rằng các quy tắc ấy phối hợp đúng.

## 2. Một quy trình không thuộc riêng một phân hệ

Có thể dùng các tên phân hệ truyền thống để trao đổi trách nhiệm, nhưng không nên xem chúng là các “đảo dữ liệu” độc lập.

| Phạm vi chức năng | Trọng tâm thường gặp | Ví dụ điểm tích hợp cần kiểm chứng |
|---|---|---|
| FI — Financial Accounting | Sổ cái, phải trả, phải thu, ngân hàng, tài sản | Nhập kho và hóa đơn mua tạo tác động kế toán nào; hóa đơn bán có ghi nhận đúng phải thu không |
| CO — Controlling | Theo dõi và phân tích chi phí, đối tượng chịu phí, chi phí sản xuất | Chi phí tiêu dùng về đúng cost center hoặc order chưa; chi phí và chênh lệch sản xuất được xử lý thế nào |
| MM — Materials Management | Mua hàng, quản lý vật tư và các nghiệp vụ tồn kho liên quan | Đơn mua, nhận hàng, kiểm tra hóa đơn và xác định tài khoản có nhất quán không |
| SD — Sales and Distribution | Đơn bán, điều kiện thương mại, giao hàng, lập hóa đơn | Số lượng giao và lập hóa đơn; giá bán, doanh thu và công nợ khách hàng |
| PP — Production Planning | Hoạch định nhu cầu, kế hoạch và thực hiện sản xuất | Nhu cầu nguyên vật liệu, xuất dùng, nhận thành phẩm và chi phí lệnh sản xuất |
| Logistics và thực thi kho | Nhận, lưu trữ, di chuyển và xuất hàng theo giải pháp đang dùng | Trạng thái vật lý có khớp lượng tồn và chứng từ trong hệ thống không |

Bảng này là bản đồ trách nhiệm khái quát. Logistics là một phạm vi nghiệp vụ rộng; doanh nghiệp có thể sử dụng các thành phần quản lý kho khác nhau. Không có quy tắc rằng hễ có quy trình giao hàng thì bắt buộc phải có một sản phẩm kho cụ thể.

Một bước cũng có thể tác động nhiều phạm vi cùng lúc. Nhập kho có định giá có thể vừa cập nhật lượng tồn vừa ghi nhận giá trị. Ngược lại, không phải bước nào cũng tạo bút toán FI, và không phải mọi nghiệp vụ mua tồn kho đều ghi chi phí ngay lên CO.

### Những quy trình thường dùng để luyện góc nhìn đầu cuối

- **Procure-to-Pay:** từ nhu cầu mua hoặc điểm bắt đầu đã thống nhất đến thanh toán nhà cung cấp. Các phần việc cốt lõi liên quan mua hàng, nhận hàng, hóa đơn và phải trả.
- **Order-to-Cash:** từ đơn hàng khách hàng đến giao hàng, lập hóa đơn, ghi nhận và thu hồi công nợ.
- **Từ hoạch định đến hoàn tất sản xuất:** từ nhu cầu sản xuất đến chuẩn bị vật tư, thực hiện, nhận thành phẩm và xử lý chi phí liên quan.
- **Record-to-Report:** từ ghi nhận giao dịch đến đối chiếu, điều chỉnh, đóng kỳ và lập báo cáo theo phạm vi đã thống nhất.

Order-to-Cash thường được mô tả từ đơn hàng đến thanh toán khách hàng; Procure-to-Pay bao gồm nhu cầu mua, đặt hàng, nhận hàng và đối chiếu, thanh toán hóa đơn. [SAP Learning — Exploring Core Business Processes](https://learning.sap.com/courses/managing-business-processes-with-sap-signavio-solutions/exploring-core-business-processes).

Tên quy trình chưa đủ để chốt phạm vi dự án. Source-to-Pay có thể bao gồm thêm hoạt động tìm nguồn và hợp đồng; Lead-to-Cash có thể mở rộng về phía trước bán hàng. Khi trao đổi, cần ghi rõ điểm bắt đầu, điểm kết thúc và các biến thể được bao phủ, thay vì chỉ viết một chữ viết tắt.

## 3. Ví dụ xuyên suốt: mua hàng rồi bán hàng tồn kho

### 3.1. Dữ kiện và giả định

Công ty thương mại A mua hàng để nhập tồn kho, sau đó bán một phần cho khách hàng. Đây là dữ liệu minh họa của bài:

| Dữ kiện | Giá trị |
|---|---|
| Đơn vị tiền tệ | VND |
| Đơn vị tính | Cái, thống nhất trên các chứng từ |
| Số lượng mua và nhận | 100 cái |
| Đơn giá mua, giá trị ghi nhận tồn | 50.000 VND/cái |
| Tổng giá trị mua | 5.000.000 VND |
| Số lượng bán và giao | 60 cái |
| Đơn giá bán | 80.000 VND/cái |
| Tổng giá trị hóa đơn bán | 4.800.000 VND |
| Giá vốn xuất bán | 50.000 VND/cái, tổng 3.000.000 VND |

Giả định không có tồn đầu kỳ, thuế, vận chuyển, chiết khấu, chênh lệch giá, chênh lệch tỷ giá hay giao dịch khác. Hàng mua được nhận đủ trước khi ghi nhận hóa đơn mua. Hàng bán được xuất kho trước khi lập hóa đơn bán. Mọi bước dùng đúng đơn vị tổ chức, đối tác, vật tư và kỳ ghi sổ; nhà cung cấp được thanh toán đủ, khách hàng trả đủ tiền. Các bút toán tiền bên dưới được trình bày gộp ở mức khái niệm; hệ thống thực tế có thể sử dụng tài khoản trung gian ngân hàng và bước đối chiếu sao kê.

Hai chuỗi mua và bán được nối bằng lượng tồn kho của cùng vật tư. Điều này không có nghĩa đơn bán luôn tham chiếu trực tiếp đến một đơn mua cụ thể, hoặc mọi mô hình kinh doanh đều phải mua trước rồi mới được lập đơn bán.

```mermaid
flowchart LR
    A[Nhu cầu mua] --> B[Đơn mua]
    B --> C[Nhập kho 100 cái]
    C --> D[Hóa đơn nhà cung cấp]
    D --> E[Thanh toán nhà cung cấp]
    C --> F[Tồn kho sẵn có]
    F --> G[Xuất giao 60 cái]
    H[Đơn bán] --> G
    G --> I[Hóa đơn khách hàng]
    I --> J[Thu tiền khách hàng]
```

### 3.2. Theo dõi phần mua hàng

Trong mô hình mua hàng thông thường, việc tạo đơn mua chưa tạo bút toán FI. Nhập kho có định giá và ghi nhận hóa đơn là những điểm tích hợp giữa MM và FI; tài khoản GR/IR đóng vai trò trung gian giữa nhận hàng và nhận hóa đơn. [SAP Learning — Understanding Purchasing (MM Integration)](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/understanding-purchasing-mm-integration).

Với dữ kiện của bài, kết quả mong đợi được cụ thể hóa như sau:

| Bước | Chức năng đang dùng | Bằng chứng cần xem | Kết quả mong đợi của ví dụ |
|---|---|---|---|
| Tạo đơn mua | Mua hàng | Đơn mua và dòng hàng | 100 cái × 50.000 = 5.000.000 VND; đúng nhà cung cấp và nơi nhận |
| Nhập kho | Nhận hàng, cập nhật tồn | Chứng từ vật tư, tham chiếu đơn mua và chứng từ kế toán liên quan | Tăng 100 cái; Nợ tồn kho 5.000.000, Có GR/IR 5.000.000 |
| Ghi nhận hóa đơn mua | Kiểm tra hóa đơn, phải trả | Chứng từ hóa đơn và bút toán liên quan | Nợ GR/IR 5.000.000, Có phải trả nhà cung cấp 5.000.000 |
| Thanh toán | Xử lý thanh toán và công nợ | Chứng từ thanh toán, trạng thái khoản phải trả, bằng chứng ngân hàng theo phạm vi | Nợ phải trả 5.000.000, Có tiền ngân hàng 5.000.000 ở cách trình bày gộp |

Sau khi nhận hàng và hóa đơn đầy đủ, đúng giá, không có đảo hay giao dịch bổ sung, phần GR/IR của chuỗi này cân bằng. Sau thanh toán đủ và xử lý bù trừ phù hợp, khoản phải trả tương ứng không còn mở. Việc thấy chứng từ thanh toán được hạch toán vẫn cần được phân biệt với việc tiền đã được ngân hàng xác nhận nếu đó là điều kiện kết thúc đã chọn.

Nếu người tư vấn chỉ kiểm thử “tạo được đơn mua”, họ mới chứng minh một chức năng. Nếu chỉ xem nhập kho thành công, họ vẫn chưa chứng minh hóa đơn đi đúng công nợ và thanh toán hoàn tất.

### 3.3. Theo dõi phần bán hàng

Tiếp tục dùng hàng đã nhận của ví dụ:

| Bước | Góc nhìn chức năng | Kết quả cần đối chiếu |
|---|---|---|
| Đơn bán | SD xác định khách hàng, hàng hóa, lượng và giá | 60 cái × 80.000 = 4.800.000 VND; đúng bên mua và điều kiện thanh toán |
| Giao hàng và ghi nhận xuất kho | Thực thi giao hàng, cập nhật tồn và giá vốn | Giảm 60 cái; trong ví dụ, Nợ giá vốn 3.000.000 và Có tồn kho 3.000.000 |
| Lập hóa đơn | Lập hóa đơn bán, chuyển thông tin kế toán | Nợ phải thu 4.800.000 và Có doanh thu 4.800.000 |
| Thu tiền | Ghi nhận tiền và xử lý khoản phải thu | Nợ tiền 4.800.000 và Có phải thu 4.800.000; khoản phải thu được xử lý đúng |

Kết quả tổng thể của chuỗi minh họa:

- Tồn cuối: 100 − 60 = **40 cái**, giá trị **2.000.000 VND**.
- Doanh thu: **4.800.000 VND**.
- Giá vốn: **3.000.000 VND**.
- Lãi gộp của lần bán: **1.800.000 VND**, chưa xét các chi phí khác.
- Phải trả và phải thu của những chứng từ này: bằng không sau khi thanh toán và thu đủ, bù trừ đúng.
- Biến động tiền ròng: 4.800.000 − 5.000.000 = **giảm 200.000 VND**.

Lãi gộp dương và tiền ròng giảm không mâu thuẫn: doanh nghiệp còn giữ hàng tồn trị giá 2.000.000 VND. Đây là lý do kiểm chứng đầu cuối phải xem cả lượng, giá trị, kết quả kinh doanh và dòng tiền; không lấy một chỉ tiêu thay cho tất cả.

### 3.4. Sản xuất và kiểm soát chi phí làm thay đổi chuỗi ra sao?

Nếu công ty tự sản xuất thay vì mua thành phẩm, chuỗi cần thêm các chức năng hoạch định và thực hiện sản xuất: xác định nhu cầu, bảo đảm nguyên vật liệu, tạo và thực hiện lệnh, xuất dùng vật tư, xác nhận hoạt động và nhận thành phẩm theo thiết kế.

Lúc này functional phải kiểm tra thêm mối liên hệ giữa PP, MM, logistics và CO: vật tư được xuất cho đối tượng nào, chi phí tập hợp ở đâu, thành phẩm được định giá thế nào và các số dư hoặc chênh lệch được xử lý ra sao. Việc lệnh sản xuất có trạng thái hoàn tất về mặt vận hành chưa đủ để kết luận mọi công việc về chi phí, quyết toán hay đóng kỳ đã hoàn thành.

Không được áp nguyên xi bút toán của ví dụ thương mại cho quy trình sản xuất. Thay đổi mô hình nghiệp vụ kéo theo thay đổi đối tượng, sự kiện, quy tắc định giá và tiêu chí kết thúc cần kiểm thử.

## 4. Ba lớp phải khớp tại mỗi điểm bàn giao

### 4.1. Dữ liệu chủ và đơn vị tổ chức

Dữ liệu chủ là nền tảng dùng lại giữa các bước: đối tác, vật tư, tài khoản, cost center và các đối tượng liên quan. Các bước phải dùng dữ liệu thích hợp trong đúng phạm vi tổ chức.

Ví dụ, một vật tư có thể có dữ liệu cho mua hàng nhưng chưa có đầy đủ dữ liệu cần cho bán hàng hoặc định giá tại nơi sử dụng. Nhà cung cấp có thể dùng được ở một phạm vi tổ chức nhưng thiếu điều kiện thanh toán ở phạm vi khác. “Đã tạo mã” chưa đồng nghĩa “sẵn sàng cho toàn bộ quy trình”.

Các câu hỏi functional cần đặt ra:

- Có đang xét đúng company code, plant, kho và phạm vi mua/bán của tình huống không?
- Mã vật tư, đối tác và đối tượng chịu phí có đúng ở từng bước không?
- Đơn vị đặt mua, đơn vị cơ sở và đơn vị lập hóa đơn có cần quy đổi không?
- Thông tin định giá, tài khoản, điều kiện thương mại và điều kiện thanh toán có đáp ứng bước sau không?

### 4.2. Chứng từ nghiệp vụ và trạng thái

Cần theo dõi quan hệ tham chiếu, không chỉ tìm các chứng từ có cùng số tiền. Mỗi loại chứng từ có định danh và trạng thái riêng. Số chứng từ thường phải được hiểu cùng ngữ cảnh như năm, company code hoặc loại đối tượng; không giả định một số nhìn thấy trên màn hình là duy nhất cho mọi phân hệ.

Đối với mua hàng, có thể đối chiếu từ dòng đơn mua sang lịch sử nhận hàng và hóa đơn, rồi tới chứng từ kế toán và khoản phải trả. Đối với bán hàng, cần theo dõi quan hệ giữa đơn bán, giao hàng, hóa đơn và chứng từ kế toán. Công cụ xem luồng chứng từ hoặc lịch sử phụ thuộc loại đối tượng và hệ thống; không phải mọi chuỗi đều hiện đầy đủ trong một màn hình chung.

Một dòng có thể được xử lý nhiều lần. Vì vậy phải cộng số lượng và giá trị của các chứng từ liên quan, xét cả đảo, trả hàng và điều chỉnh. Không so một đơn mua 100 cái với một lần nhận 40 cái rồi kết luận thiếu 60 cái là lỗi hệ thống ngay lập tức.

### 4.3. Bút toán và đối tượng quản trị

Tại một sự kiện có tác động giá trị, cần kiểm tra:

1. Có phát sinh chứng từ kế toán theo thiết kế không?
2. Tài khoản Nợ/Có, số tiền, tiền tệ và ngày ghi sổ có đúng không?
3. Đối tác, company code và thông tin quản trị liên quan có đúng không?
4. Khoản công nợ, tài khoản trung gian và đối tượng chi phí có trạng thái mong đợi không?

Không phải cứ tổng Nợ bằng tổng Có là nghiệp vụ đúng. Bút toán có thể cân nhưng vào sai tài khoản, sai đối tác, sai kỳ hoặc sai cost center. Tương tự, không nên đòi có chi phí CO ngay khi mua hàng tồn kho nếu bản chất sự kiện mới là ghi nhận một tài sản tồn kho.

Khi đối chiếu báo cáo, phải thống nhất phạm vi: kỳ, ngày chốt, tiền tệ, đơn vị tổ chức, loại tồn và tiêu chí chọn chứng từ. Hai báo cáo khác bộ lọc có thể cho số khác dù cùng dữ liệu nền.

## 5. Cách chuyển yêu cầu thành thiết kế functional

Giả sử người dùng yêu cầu: “Khi mua hàng, hệ thống phải kiểm soát không thanh toán hóa đơn vượt mức được phép.” Nếu chỉ ghi “cấu hình dung sai hóa đơn trong MM”, tài liệu mới nêu một phần giải pháp.

Một mô tả đủ để thiết kế và kiểm thử nên bao gồm:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Kết quả nghiệp vụ | Khoản vượt nào phải được phát hiện, chặn hoặc yêu cầu phê duyệt? |
| Phạm vi | Mua tồn kho, mua tiêu dùng hay dịch vụ; tổ chức nào áp dụng? |
| Dữ kiện so sánh | Theo đơn mua, lượng nhận, giá, giá trị hay kết hợp? |
| Phản ứng hệ thống | Từ chối ghi nhận, cảnh báo, hay ghi nhận kèm chặn thanh toán? |
| Trách nhiệm xử lý | Ai xác minh hàng, ai xử lý chênh lệch, ai được gỡ chặn? |
| Điểm bàn giao | Trạng thái từ kiểm tra hóa đơn ảnh hưởng thế nào tới chọn khoản thanh toán? |
| Bằng chứng nghiệm thu | Chứng từ, trạng thái, bút toán và kết quả chạy thanh toán nào chứng minh yêu cầu? |

“Chặn ghi nhận hóa đơn” và “ghi nhận hóa đơn nhưng chặn thanh toán” là hai hành vi khác nhau. Trường hợp thứ hai có thể đã tạo công nợ nhưng chưa được đưa vào thanh toán. Phải chỉ rõ hành vi mong đợi và kiểm chứng trên cấu hình, dữ liệu của hệ thống thực tế.

Về tổ chức công việc, chủ quy trình chịu trách nhiệm kết quả chung; các chuyên gia phân hệ chịu trách nhiệm thiết kế phần chức năng và xác nhận điểm bàn giao. Một vấn đề tích hợp cần người điều phối theo chuỗi bằng chứng, kể cả khi nguyên nhân cuối cùng nằm trong cấu hình của một phân hệ.

## 6. Kiểm thử chức năng và kiểm thử đầu cuối

### 6.1. Chọn phép kiểm theo điều cần chứng minh

| Phép kiểm | Ví dụ | Kết luận được phép rút ra |
|---|---|---|
| Kiểm thử một chức năng | Hóa đơn vượt dung sai phát sinh đúng thông báo hoặc trạng thái thiết kế | Quy tắc này hoạt động trong dữ kiện đã thử |
| Kiểm thử một điểm tích hợp | Nhập kho tạo đúng lượng, giá trị và tài khoản liên quan | Điểm bàn giao nhận hàng → kế toán đúng trong tình huống đã thử |
| Kiểm thử đầu cuối | Chạy từ nhu cầu mua đến nhận hàng, hóa đơn, thanh toán và đối chiếu | Toàn bộ chuỗi trong phạm vi, biến thể và dữ kiện đã thử tạo kết quả đúng |
| Người dùng nghiệm thu | Người có vai trò nghiệp vụ xác nhận tình huống đáp ứng tiêu chí công việc | Quy trình đáp ứng yêu cầu đã thống nhất trong phạm vi nghiệm thu |

Một kịch bản đầu cuối có nhiều thao tác nhưng thiếu đối chiếu đầu ra vẫn chưa cung cấp bằng chứng đầy đủ. Số lần nhấn nút hoặc số chứng từ tạo ra không thay thế tiêu chí về lượng, giá trị, trạng thái và trách nhiệm.

### 6.2. Mẫu thiết kế kịch bản có thể thực thi

Với mỗi kịch bản, ghi đủ:

1. **Mục tiêu và ranh giới:** sự kiện bắt đầu, điều kiện kết thúc, phạm vi tổ chức.
2. **Tiền đề:** dữ liệu chủ, tồn, công nợ, kỳ ghi sổ và quyền thực hiện cần có.
3. **Dữ kiện:** số lượng, đơn giá, tiền tệ, ngày, đối tác và biến thể.
4. **Các bước và người thực hiện:** rõ đầu vào, tham chiếu chứng từ và điểm bàn giao.
5. **Kết quả mong đợi:** lượng, giá trị, bút toán, trạng thái và điều kiện chọn hoặc chặn bước sau.
6. **Bằng chứng:** định danh chứng từ, lịch sử hoặc luồng, thông tin kế toán và kết quả đối chiếu.

Ngoài luồng bình thường, nên chọn các biến thể liên quan yêu cầu: nhận một phần, hóa đơn từng phần, trả hàng, đảo chứng từ, chênh lệch giá, sai đơn vị tính hoặc giao dịch qua hai kỳ. Không cần thử mọi biến thể trong cùng một ca; mỗi ca phải có dữ kiện và kết quả kỳ vọng riêng.

Một luồng chuẩn chạy đúng chưa chứng minh quy trình hoàn chỉnh khi có ngoại lệ. Ví dụ, sau khi đảo một lần nhập kho, lượng tồn, GR/IR, lịch sử đơn mua và điều kiện xử lý hóa đơn tiếp theo phải được đánh giá lại theo tình huống.

## 7. Khoanh vùng sai lệch bằng tư duy đầu cuối

Khi có sai lệch, bắt đầu từ kết quả quan sát được rồi lần về sự kiện tạo ra nó. Không gán lỗi theo người báo hoặc tên màn hình.

| Hiện tượng | Bằng chứng cần kiểm tra trước | Hướng khoanh vùng |
|---|---|---|
| Đã nhập hàng nhưng tồn báo cáo không tăng như mong đợi | Chứng từ nhận, plant, kho, loại tồn, ngày và các chứng từ đảo | Nhận sai phạm vi, loại tồn khác, bộ lọc báo cáo hoặc nghiệp vụ đã bị đảo |
| Nhập kho có lượng đúng nhưng giá trị hoặc tài khoản sai | Dữ liệu định giá, đặc tính giao dịch, xác định tài khoản và bút toán thực tế | Có thể nằm ở dữ liệu chủ hoặc cấu hình tích hợp MM–FI |
| Có hóa đơn mua nhưng chưa được chọn thanh toán | Hạn thanh toán, trạng thái chặn, phương thức thanh toán, phạm vi lần chạy | Có thể là hành vi kiểm soát đúng hoặc thiếu dữ liệu; chưa đủ căn cứ gọi là lỗi FI |
| Có hóa đơn bán nhưng thiếu phải thu tương ứng | Trạng thái chuyển kế toán, thông báo lỗi, đối tác, tài khoản và kỳ ghi sổ | Điểm tích hợp lập hóa đơn–kế toán có thể chưa hoàn tất |
| Chi phí đúng tổng nhưng về sai bộ phận | Dòng hạch toán, cost center/order và quy tắc dẫn xuất | Sai phân bổ trách nhiệm quản trị dù bút toán vẫn cân |
| Lệnh sản xuất đã hoàn thành nhưng còn số dư chi phí | Trạng thái nghiệp vụ, chi phí thực tế, nhận thành phẩm và công việc đóng kỳ | Hoàn thành vật lý và hoàn thành tài chính có thể ở hai thời điểm khác nhau |

Một trình tự làm việc hiệu quả:

1. Xác nhận điều đang quan sát có thực sự khác kết quả mong đợi hay chỉ khác thời điểm, phạm vi hoặc cách đọc báo cáo.
2. Xác định chứng từ gốc, dòng chứng từ và các bước xử lý tiếp theo; xét cả nghiệp vụ đảo.
3. Tìm điểm đầu tiên mà dữ liệu hoặc trạng thái lệch khỏi kỳ vọng.
4. Phân biệt nguyên nhân từ yêu cầu, dữ liệu chủ, cấu hình, nhập liệu, quyền, xử lý nền hoặc giao tiếp hệ thống.
5. Sau xử lý, chạy lại phần chuỗi bị ảnh hưởng và đối chiếu kết quả đầu cuối liên quan.

Không sửa tay một bút toán chỉ để hai báo cáo khớp trước khi hiểu nguyên nhân. Một điều chỉnh không đi cùng xử lý nguồn có thể làm số dư có vẻ hợp lý trong khi chứng từ vận hành, công nợ hoặc tồn kho vẫn sai.

## 8. Bài tập tự kiểm tra

### Đề bài

Đây là ca độc lập, không cộng với ví dụ mua 100 cái ở trên.

Doanh nghiệp mua tồn kho 40 cái vật tư B, đơn giá 100.000 VND/cái. Không có tồn đầu kỳ, thuế, phụ phí, chênh lệch giá, xuất kho hoặc đảo chứng từ. Toàn bộ 40 cái đã nhập kho có định giá. Nhà cung cấp mới xuất và doanh nghiệp mới ghi nhận hóa đơn cho 30 cái, cùng đơn giá; hợp đồng cho phép hóa đơn từng phần. Chưa thanh toán khoản nào. Các chứng từ đều thuộc đúng đơn vị tổ chức, cùng ngày chốt đang xét.

Hãy trả lời:

1. Kiểm tra tạo đơn mua thành công đã đủ kết luận quy trình đầu cuối hoàn tất chưa?
2. Lượng và giá trị tồn, số phải trả và số dư GR/IR của ca này là bao nhiêu?
3. GR/IR chưa hết số dư có tự động chứng minh lỗi không?
4. Để xác nhận chuỗi mua và thanh toán hoàn tất, còn phải kiểm chứng sự kiện và bằng chứng nào?
5. Nếu mua tiêu dùng trực tiếp cho cost center thay vì nhập tồn kho, vì sao không thể dùng nguyên xi kết quả kỳ vọng về tồn kho của ca này?

### Tự đối chiếu

1. **Chưa đủ.** Tạo đơn mua chỉ chứng minh một bước. Đã nhận hàng và mới có hóa đơn một phần cũng chưa đáp ứng điều kiện hoàn tất toàn bộ chuỗi mua và thanh toán.
2. Tồn kho là **40 cái, 4.000.000 VND**. Nhập kho: Nợ tồn kho 4.000.000, Có GR/IR 4.000.000. Hóa đơn 30 cái: Nợ GR/IR 3.000.000, Có phải trả 3.000.000. Do đó phải trả còn **3.000.000 VND**, GR/IR còn **dư Có 1.000.000 VND**.
3. **Không tự động là lỗi.** Trong dữ kiện đã cho, số dư phản ánh 10 cái đã nhận nhưng chưa được lập và ghi nhận hóa đơn. Cần đối chiếu theo dòng đơn mua và thời điểm; không kết luận chỉ từ một số dư tổng.
4. Cần xử lý hóa đơn còn lại hoặc một kết quả nghiệp vụ khác được chấp thuận cho phần còn lại, xử lý mọi chênh lệch nếu phát sinh, thanh toán công nợ và đối chiếu theo điều kiện kết thúc đã chọn. Nếu nhận đủ hóa đơn còn lại đúng giá và không có nghiệp vụ mới, GR/IR của ca này sẽ cân; sau thanh toán đủ và bù trừ đúng, phải trả tương ứng sẽ được tất toán.
5. Bản chất sử dụng đã đổi. Mua tiêu dùng trực tiếp có thể ghi chi phí và đối tượng chịu phí theo thiết kế thay cho tài sản tồn kho. Cần xác định lại cấu hình, hạch toán và tiêu chí CO; không được giữ kỳ vọng tăng tồn chỉ vì vẫn sử dụng chức năng mua hàng.

## 9. Những điểm cần nhớ khi làm SAP Functional

Một chức năng chạy đúng là bằng chứng cục bộ; một quy trình đầu cuối chạy đúng đòi hỏi các đầu ra và điểm bàn giao của cả chuỗi cùng nhất quán. Phân hệ giúp tổ chức chuyên môn, còn kết quả kinh doanh quyết định phạm vi kiểm chứng.

Khi nhận yêu cầu hoặc xử lý lỗi, hãy mô tả được bốn điều: chuỗi đang bắt đầu và kết thúc ở đâu; ai bàn giao cho ai; chứng từ và dữ liệu nào đi qua điểm bàn giao; lượng, giá trị và trạng thái nào chứng minh kết quả. Từ đó mới xác định phần cấu hình, dữ liệu chủ và kiểm thử mà từng nhóm functional cần chịu trách nhiệm.