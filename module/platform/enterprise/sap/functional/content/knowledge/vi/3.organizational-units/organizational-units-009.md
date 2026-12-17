# Phân tích ảnh hưởng của cấu trúc tổ chức đến hạch toán và giao dịch nội bộ

## 1. Cùng một mục đích vận hành có thể tạo cách ghi nhận khác nhau

“Chuyển hàng sang đơn vị khác” là mô tả chưa đủ để xác định bút toán. Hai kho có thể nằm trong cùng plant; hai plant có thể cùng company code; hoặc hai plant thuộc hai company code khác nhau. Mỗi ranh giới có thể dẫn đến cách cập nhật số lượng, giá trị, chứng từ và quan hệ nội bộ khác nhau.

Tương tự, việc một bộ phận mua hoặc thanh toán hộ không tự chứng minh phải lập hóa đơn bán hàng nội bộ. Cần xác định quy trình được sử dụng và đơn vị chịu nghĩa vụ kế toán ở từng bước.

Trong **SAP_FUNCTIONAL**, phân tích này nối nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Functional phải đối chiếu dữ liệu chủ, chứng từ và bút toán để giải thích tác động của cấu trúc, thay vì chọn cách xử lý chỉ từ tên phòng ban hoặc vị trí vật lý.

Sau bài này, người học có thể:

- Nhận diện những ranh giới tổ chức ảnh hưởng đến ghi nhận.
- Phân biệt chuyển nội bộ trong một company code với nghiệp vụ nhiều company code.
- Giải thích vai trò của valuation area, sales organization và controlling area.
- Dự kiến bộ chứng từ và điểm đối chiếu cho một tình huống.
- Kiểm tra số lượng, giá trị và số dư nội bộ mà không cộng trùng hoặc bù trừ sai.

## 2. Những đơn vị cần đặt lên cùng một bản đồ

### 2.1. Company code: phạm vi ghi nhận kế toán

Company code là đơn vị trọng tâm để tổ chức sổ sách và báo cáo tài chính độc lập trong thiết kế SAP. Khi một nghiệp vụ liên quan nhiều company code, cần giữ khả năng đối chiếu và cân đối trong từng đơn vị.

Không nên coi “cùng tập đoàn” là bằng chứng có thể dùng chung một chứng từ kế toán cho tất cả đơn vị. Trong giao dịch FI nhiều company code, hệ thống tạo các chứng từ cho từng company code và liên kết theo cơ chế của nghiệp vụ. [SAP Learning — Posting Cross-Company Code Transactions](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/posting-cross-company-code-transactions).

Cũng cần phân biệt company code với company hoặc đơn vị hợp nhất trong mô hình của dự án. Không tự giả định các mã này luôn giống nhau hoặc có quan hệ một-một. Khi đối chiếu bên nội bộ, phải dùng đúng ánh xạ đối tác và đơn vị báo cáo.

### 2.2. Plant và storage location: phạm vi vận hành hàng hóa

Plant tham gia các nghiệp vụ mua, sản xuất, tồn kho và đáp ứng hàng. Storage location phân chia nơi quản lý tồn trong một plant. Một plant được gán cho một company code trong mô hình tổ chức tương ứng; nhiều plant có thể thuộc cùng company code.

Tuy nhiên, plant không chỉ là địa chỉ vật lý. Một site thực tế có thể được mô hình hóa theo thiết kế khác nhau; cần kiểm tra mã và quan hệ thực tế trên chứng từ.

Chuyển giữa hai storage location trong cùng plant khác chuyển sang plant khác. Cùng thành phố hoặc cùng tòa nhà không quyết định giao dịch có vượt ranh giới company code hay valuation area không.

### 2.3. Valuation area: phạm vi quản lý giá trị tồn

Valuation area là mức tổ chức dùng để định giá vật tư. Tùy sản phẩm, release và thiết kế được hỗ trợ, cần xác nhận mức định giá thực tế. Tài liệu SAP về MM mô tả mức định giá theo plant hoặc company code trong phạm vi áp dụng. [SAP Help — Valuation Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/585eb6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001).

Đây là lý do không thể chỉ nhìn company code để kết luận chuyển plant có hay không có bút toán. Nếu hai plant là hai valuation area, việc chuyển có thể cập nhật giá trị và tạo chứng từ kế toán, dù cùng company code.

Không đổi mức định giá để làm một ca thử có ít chứng từ hơn. Đây là quyết định nền tảng có phụ thuộc rộng và phải được xác định trong thiết kế hệ thống.

### 2.4. Sales organization: trách nhiệm bán và liên kết kế toán

Sales organization liên kết với company code của hoạt động bán. Plant giao hàng có thể thuộc company code khác với sales organization nhận đơn. Khi đó, cần một quy trình bán liên công ty phù hợp, thay vì mặc định là bán hàng thông thường trong một đơn vị.

SAP mô tả intercompany sales trong tình huống sales organization và plant thuộc các company code khác nhau: đơn vị bán xử lý quan hệ với khách, còn đơn vị cung ứng có quan hệ tính phí nội bộ theo kịch bản. [SAP Help — Intercompany Sales Processing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/e770b6535fe6b74ce10000000a174cb4.html).

Quan hệ distribution chain và plant cần được thiết lập theo phạm vi. Việc plant có tồn không tự chứng minh mọi sales organization được phép sử dụng plant đó.

### 2.5. Controlling area và đối tượng chi phí

Controlling area tổ chức phạm vi quản trị chi phí. Cost center, lệnh và các đối tượng khác giúp xác định nơi nhận hoặc phân tích chi phí. Khi nhiều company code tham gia cùng phạm vi CO, phải xác nhận điều kiện tương thích và nghiệp vụ được hỗ trợ.

Cùng controlling area không xóa ranh giới company code trong kế toán tài chính. Một phân bổ chi phí có thể cần được phản ánh vào FI theo thiết kế; không chỉ xem kết quả CO rồi kết luận từng đơn vị đã cân đối và đối chiếu đầy đủ.

## 3. Phân loại giao dịch trước khi dự kiến bút toán

| Câu hỏi | Vì sao ảnh hưởng cách xử lý? |
|---|---|
| Nguồn và đích là storage location, plant hay company code nào? | Xác định ranh giới số lượng, định giá và sổ sách |
| Có thay đổi valuation area không? | Xác định tác động giá trị tồn trong kịch bản |
| Dùng transfer posting, stock transport order hay quy trình bán/mua nội bộ? | Quyết định bộ chứng từ và sự kiện ghi nhận |
| Có giao hàng, hóa đơn hoặc thanh toán không? | Không phải mọi chuyển nội bộ đều cần các bước này |
| Có đối tượng CO hoặc profit center liên quan không? | Ảnh hưởng phân tích quản trị và các cân đối chi tiết |
| Giá trị chuyển là giá định giá hay giá tính phí nội bộ? | Có thể tạo chênh lệch hoặc kết quả kinh doanh khác nhau |
| Dùng một bước hay nhiều bước? | Có thể phát sinh tồn đang chuyển và khác biệt thời điểm |
| Tiền tệ, ngày và kỳ của hai bên là gì? | Quyết định quy đổi và đối chiếu cuối kỳ |

Một cụm từ như “nội bộ” cần được thay bằng tên quy trình cụ thể. “Nội bộ giữa phòng ban”, “giữa plant” và “giữa company code” là các ranh giới khác nhau.

## 4. Chuyển hàng trong cùng plant

### 4.1. Trường hợp thông thường

Chuyển cùng vật tư giữa hai storage location trong cùng plant, giữ cùng ngữ cảnh định giá, chủ yếu thay đổi nơi phân bố số lượng. Trong quy trình chuyển storage location thông thường này, không tạo thêm chứng từ kế toán chỉ vì đổi vị trí tồn. [SAP Help — Storage Location Transfer](https://help.sap.com/docs/SAP_ERP/75c4b203fca64320b998cc04e2eb1468/a764bd534f22b44ce10000000a174cb4.html?locale=en-US).

Phạm vi nhận định phải được giữ rõ: nếu đồng thời thay đổi loại định giá, vật tư, quyền sở hữu hoặc thực hiện một nghiệp vụ khác, cần phân tích lại. Không dùng nguyên tắc chuyển vị trí thông thường để kết luận cho mọi loại transfer posting.

### 4.2. Ví dụ số lượng

Vật tư M tại plant P100 có 40 đơn vị ở kho A và 10 đơn vị ở kho B. Chuyển một bước 8 đơn vị từ A sang B, không có giao dịch khác:

```text
Kho A sau chuyển = 40 − 8 = 32
Kho B sau chuyển = 10 + 8 = 18
Tổng plant sau chuyển = 32 + 18 = 50
```

Tổng plant không thay đổi. Chứng từ vật tư phải phản ánh đúng nguồn và đích. Việc không có chứng từ FI trong điều kiện này không chứng minh giao dịch thất bại.

Nếu dùng hai bước, cần xem trạng thái tồn giữa các bước theo quy trình. Không chỉ so tồn khả dụng ở kho gửi với tồn khả dụng kho nhận rồi kết luận thiếu hàng; phần lượng có thể đang được quản lý ở trạng thái chuyển.

## 5. Chuyển giữa plant trong cùng company code

### 5.1. Cùng đơn vị kế toán vẫn có thể đổi giá trị theo plant

Khi hai plant thuộc các valuation area khác nhau, chuyển plant dẫn đến cập nhật số lượng và giá trị; chứng từ kế toán có thể được tạo song song với chứng từ vật tư trong quy trình chuyển tương ứng. [SAP Help — Stock Transfer From Plant to Plant](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/b664bd534f22b44ce10000000a174cb4.html).

Cần đọc vật tư ở cả hai plant, phương pháp định giá, tài khoản và mọi chênh lệch có thể phát sinh. Không mặc định giá tại nơi nhận luôn bằng giá nơi gửi trong mọi mô hình.

### 5.2. Ca học tập độc lập: chuyển 10 đơn vị

Giả định P100 và P110 cùng thuộc C100, mỗi plant là một valuation area. Vật tư M được định giá cho ca chuyển ở mức 50.000 VND/đơn vị; dữ liệu nhận tương thích, không chênh lệch giá, không thuế hoặc phí. Dùng chuyển một bước đã được chuẩn bị. Tồn đầu P100 là 100 đơn vị, P110 là 20.

```text
Giá trị chuyển = 10 × 50.000 = 500.000 VND
P100 sau chuyển = 100 − 10 = 90 đơn vị
P110 sau chuyển = 20 + 10 = 30 đơn vị
Tổng hai plant = 120 đơn vị, không đổi
```

Tác động giá trị khái quát theo giả định:

| Phạm vi | Thay đổi tồn theo lượng | Thay đổi giá trị tồn |
|---|---:|---:|
| P100 | −10 | −500.000 VND |
| P110 | +10 | +500.000 VND |
| C100 tổng hai plant | 0 | 0 VND |

Ở mức ý nghĩa, tồn nơi nhận được ghi tăng và tồn nơi gửi được ghi giảm. Các dòng kế toán thực tế phụ thuộc tài khoản, cách gộp dòng và đặc tính được cập nhật. Nếu cả hai dùng cùng tài khoản sổ cái, không nên đòi hỏi tổng số dư tài khoản đó thay đổi; cần đọc chiều tổ chức và dòng liên quan.

Trong ca này không thiết kế bán hàng hoặc hóa đơn nội bộ, nên không coi 500.000 VND là doanh thu. Đây là giá trị tồn chuyển trong cùng đơn vị kế toán theo giả định.

### 5.3. Một bước khác hai bước về thời điểm

Một bước thực hiện ghi nhận chuyển theo cùng sự kiện; hai bước cho phép theo dõi giai đoạn hàng đang chuyển. Với quy trình khác như stock transport order có giao hàng, cần đọc hướng dẫn và tác động của chính quy trình đó.

Không áp một quy tắc thời điểm cho mọi loại tồn đang chuyển. Tài liệu của kịch bản mới cho biết khi nào giá trị được cập nhật, nơi nào đang giữ giá trị và khi nào lượng trở thành khả dụng tại đích.

## 6. Nghiệp vụ nhiều company code: không chỉ một cách xử lý

### 6.1. Cross-company FI không đồng nghĩa intercompany billing

Một hóa đơn hoặc thanh toán có thể liên quan nhiều company code theo quy trình FI được hỗ trợ. Các dòng phải thu và phải trả giữa company code giúp từng đơn vị có chứng từ cân đối. Điều này khác lập hóa đơn bán nội bộ qua SD.

Ví dụ, một company code thanh toán tập trung cho công nợ của các đơn vị khác là một trường hợp cần phân tích quan hệ thanh toán và clearing. SAP mô tả việc tạo các khoản phải thu/phải trả nội bộ và chứng từ clearing theo phạm vi tham gia. [SAP Help — Cross-Company Code Clearing](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/d7e9d353ca9f4408e10000000a174cb4.html).

Không tự thêm intercompany billing vào mọi tình huống chỉ vì có hai company code. Cũng không bỏ hóa đơn nội bộ khỏi một quy trình bán liên công ty đã được thiết kế vì “cùng tập đoàn”.

### 6.2. Ca học tập độc lập: một hóa đơn chi phí chung

C100 nhận hóa đơn dịch vụ 1.000.000 VND từ nhà cung cấp ngoài. Theo quy tắc của ca, chi phí thuộc C100 là 60%, thuộc C200 là 40%. Công nợ với nhà cung cấp được ghi tại C100. Giả định hệ thống hỗ trợ và đã cấu hình nghiệp vụ FI nhiều company code này; dùng các tài khoản nội bộ thích hợp.

Không thuế, không phí, cùng tiền tệ VND, chưa thanh toán, không chênh lệch khác. Ca này độc lập với các ca chuyển tồn trong bài.

```text
Chi phí C100 = 1.000.000 × 60% = 600.000 VND
Chi phí C200 = 1.000.000 × 40% = 400.000 VND
```

Bút toán khái quát:

| Company code | Nợ | Có |
|---|---|---|
| C100 | Chi phí thuộc C100: 600.000 | Phải trả nhà cung cấp ngoài: 1.000.000 |
| C100 | Phải thu nội bộ từ C200: 400.000 | — |
| C200 | Chi phí thuộc C200: 400.000 | Phải trả nội bộ cho C100: 400.000 |

Dấu “—” chỉ để trình bày dòng tiếp của cùng chứng từ C100, không phải một bút toán thiếu đối ứng. Theo giả định:

```text
C100: Tổng Nợ 1.000.000 = Tổng Có 1.000.000
C200: Tổng Nợ   400.000 = Tổng Có   400.000
Chi phí hai đơn vị = 600.000 + 400.000 = 1.000.000 VND
Phải thu C100 với C200 = Phải trả C200 với C100 = 400.000 VND
```

Mỗi company code cần được kiểm tra riêng, rồi đối chiếu quan hệ nội bộ. Không chỉ cộng hai chứng từ lại thấy cân rồi bỏ qua việc một đơn vị ghi sai.

Các tên tài khoản mô tả vai trò kinh tế, không phải mã tài khoản bắt buộc. Số chứng từ và cơ chế liên kết thực tế theo hệ thống. Một tài khoản kỹ thuật mang tên “clearing” không tự chứng minh khoản đã được thanh toán hoặc bù trừ xong.

### 6.3. Khi C100 thanh toán nhà cung cấp

Nếu sau đó C100 trả đủ 1.000.000 VND theo quy trình thanh toán, công nợ với nhà cung cấp được xử lý theo các chứng từ tương ứng. Điều đó không tự xóa khoản C200 còn phải trả C100.

Cần phân biệt hai quan hệ:

- C100 với nhà cung cấp ngoài.
- C100 với C200.

Việc hoàn tất một quan hệ chưa chứng minh quan hệ còn lại đã được quyết toán. Trong bài chưa có dữ kiện thanh toán nội bộ nên không kết luận số dư 400.000 VND đã hết.

## 7. Phân biệt chuyển tồn liên công ty và bán liên công ty

### 7.1. Chuyển tồn giữa các company code

Khi plant nguồn và đích thuộc các company code khác nhau, phải xác định phương án: chuyển trực tiếp, stock transport order hoặc quy trình có giao hàng và hóa đơn theo khả năng của sản phẩm.

SAP mô tả nhiều thủ tục chuyển tồn, với sự khác biệt về bộ chứng từ và cách đối ứng giá trị. Không phải mọi thủ tục đều có cùng hóa đơn hoặc cùng thời điểm ghi nhận. [SAP Help — Stock Transfer Procedures](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/5213b953495bb44ce10000000a174cb4.html).

Một phương án chuyển trực tiếp có thể sử dụng các tài khoản đối ứng giữa company code theo cấu hình. Một phương án mua/bán nội bộ có hóa đơn cần dữ liệu khách hàng, nhà cung cấp, giá và quy trình công nợ tương ứng. Không lấy bút toán của phương án này làm kỳ vọng bắt buộc cho phương án kia.

### 7.2. Bán liên công ty cho khách ngoài

Giả sử sales organization thuộc C100 nhận đơn từ khách, nhưng plant thuộc C200 giao hàng cho khách đó. C100 là bên bán trong quan hệ với khách, còn C200 thực hiện cung ứng và có quan hệ tính phí nội bộ theo kịch bản.

```mermaid
flowchart LR
    K[Khách ngoài] -->|Đặt hàng| A[Sales organization thuộc C100]
    A -->|Yêu cầu đáp ứng theo quy trình| B[Plant thuộc C200]
    B -->|Giao hàng| K
    A -->|Hóa đơn khách theo thiết kế| K
    B -->|Tính phí nội bộ theo kịch bản| A
```

Đây khác với việc C100 mua hàng vào tồn của mình từ C200. Cần xác định hàng được giao cho ai, tồn ở đâu và thời điểm các quan hệ được ghi nhận.

Các quy trình intercompany cổ điển và advanced intercompany có thể có bộ đối tượng và cơ chế theo dõi khác nhau. Functional cần chọn tài liệu đúng edition, release và scope, không trộn hai luồng thành một sơ đồ cố định.

### 7.3. Giá trị nội bộ khác giá trị nhóm

Ví dụ minh họa độc lập: trong một giao dịch mua/bán nội bộ được thiết kế, C200 chuyển 10 đơn vị hàng có giá trị sổ tại bên bán 80.000 VND/đơn vị, với giá tính phí cho C100 là 120.000 VND/đơn vị. Giả định toàn bộ giao dịch mua/bán đã hoàn tất, hàng vẫn còn ở C100, không thuế, không phí hoặc chênh lệch khác.

```text
Giá trị sổ tại bên bán = 10 × 80.000 = 800.000 VND
Giá tính phí nội bộ = 10 × 120.000 = 1.200.000 VND
Chênh giữa giá nội bộ và giá trị sổ nguồn = 400.000 VND
```

Theo giả định, số liệu ở sổ riêng có thể phản ánh giá mua nội bộ tại C100 và kết quả bán tại C200. Khi xem toàn nhóm, phần chênh 400.000 VND trong hàng chưa bán ra ngoài cần được đánh giá theo quy tắc hợp nhất và định giá của dự án.

Không tự sửa giá sổ của một company code để làm báo cáo nhóm khớp. Đối chiếu sổ riêng, định giá quản trị và xử lý hợp nhất là các phạm vi khác nhau. Bài này chỉ chỉ ra tác động tổ chức, chưa hướng dẫn triển khai đầy đủ quy trình hợp nhất hoặc giá chuyển giao.

## 8. Những chiều quản trị không được bỏ qua

### 8.1. Profit center và segment

Một giao dịch trong cùng company code vẫn có thể chuyển giá trị giữa các profit center hoặc chiều quản trị khác. Thiết kế document splitting, cân đối theo chiều và quy tắc suy diễn có thể ảnh hưởng các dòng cần kiểm tra.

Do đó, “tổng company code không đổi” không có nghĩa không có tác động quản trị. Cần đối chiếu đúng chiều mà yêu cầu đặt ra, nhưng không mặc định mọi hệ thống đều có cùng quy tắc cân đối chi tiết.

### 8.2. Đối tượng chi phí

Chi phí có thể vào sai cost center hoặc lệnh dù tài khoản sổ cái và tổng tiền đúng. Khi phân bổ giữa đơn vị, cần kiểm tra đối tượng thuộc company code nào, có hiệu lực và trạng thái nào, đồng thời nghiệp vụ được hỗ trợ trong phạm vi CO nào.

Không đổi company code của đối tượng hiện hữu một cách tùy ý để làm giao dịch đi qua. Cần đánh giá lịch sử, thời gian hiệu lực và điều kiện thay đổi của đối tượng.

### 8.3. Tiền tệ và kỳ

Hai bên có thể xem cùng giao dịch bằng tiền tệ hoặc mốc kỳ khác nhau. Đối chiếu cần chọn cùng ngữ nghĩa tiền tệ và định nghĩa số tiền, xác định ngày ghi nhận, tỷ giá và trạng thái xử lý.

Nếu bên bán đã ghi nhận hóa đơn mà bên mua chưa nhận được hoặc chưa xử lý, chênh lệch có thể là thời điểm; nếu tiền hoặc đối tác sai, cần điều tra dữ liệu và quy tắc. Không dùng lý do “khác thời điểm” để bỏ qua một khoản chưa được giải thích.

## 9. Quy trình phân tích một yêu cầu giao dịch nội bộ

### Bước 1: Vẽ nguồn, đích và các quan hệ gán

Ghi company code, plant, storage location, valuation area, sales organization, purchasing organization và đối tượng CO liên quan theo phạm vi. Không cần đưa mọi đơn vị vào mọi ca; chỉ lấy những đơn vị thực sự quyết định hành vi.

### Bước 2: Xác định loại quy trình

Chọn rõ là chuyển tồn, stock transport order, bán liên công ty, hóa đơn chi phí chung, thanh toán tập trung hay phân bổ quản trị. Nêu điều kiện và giới hạn của phương án.

### Bước 3: Xác định sự kiện ghi nhận

Với từng bước, hỏi: có thay đổi lượng không, thay đổi giá trị không, có chứng từ kế toán không, thuộc đơn vị nào và có phát sinh quan hệ nội bộ không? Tách tạo yêu cầu với ghi nhận hàng, tạo hóa đơn và thanh toán.

### Bước 4: Dự kiến chứng từ và bút toán theo giả định

Nêu đủ giá, tiền tệ, điều kiện thuế hoặc phí được xét, thời điểm và phương pháp. Nếu dữ kiện còn thiếu, ghi điều kiện cần làm rõ thay vì tự khẳng định một bộ bút toán duy nhất.

### Bước 5: Kiểm thử và nối chuỗi bằng chứng

Lưu chứng từ nguồn, dòng, chứng từ sau, khóa liên kết liên công ty và kết quả kế toán. Đối chiếu từng đơn vị trước, sau đó quan hệ giữa các đơn vị.

### Bước 6: Xác định cách xử lý ngoại lệ và đảo

Kiểm tra phụ thuộc trước khi đảo. Một quy trình có hai chứng từ FI hoặc nhiều đối tượng logistics cần cơ chế xử lý phù hợp, tránh sửa một bên làm lệch quan hệ còn lại. Không coi khôi phục cấu hình là đã đảo các giao dịch đã phát sinh.

## 10. Bảng đối chiếu nên có khi kiểm thử

| Phạm vi | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| Cấu trúc | Nguồn và đích thực tế thuộc đơn vị nào? | Quan hệ gán và dữ liệu trên dòng giao dịch |
| Số lượng | Gửi, nhận, đang chuyển và đảo có giải thích được không? | Chứng từ vật tư và tồn theo loại trạng thái |
| Định giá | Giá trị được cập nhật ở đâu, theo giá và tiền nào? | Dữ liệu định giá, chứng từ và trường tiền tệ |
| Kế toán từng company code | Đúng tài khoản, đối tượng và kỳ chưa? | Chứng từ kế toán đầy đủ từng đơn vị |
| Quan hệ nội bộ | Phải thu và phải trả có cùng đối tác, tham chiếu và ngữ nghĩa không? | Tài khoản hoặc công nợ nội bộ theo phương án |
| Luồng hóa đơn | Có đúng loại hóa đơn và bên phát hành/nhận không? | Chứng từ hóa đơn, xử lý nhận và trạng thái |
| CO và quản trị | Chi phí, profit center hoặc chiều liên quan có đúng không? | Dòng chi phí và báo cáo đúng phạm vi |
| Kết thúc | Giao dịch hoàn tất, đang chờ hay đã đảo? | Trạng thái và kết quả ròng |

Chỉ chọn các dòng phù hợp với ca. Một chuyển kho thông thường không cần bằng chứng hóa đơn; một giao dịch nhiều company code không thể chỉ có ảnh tổng tồn để chứng minh hoàn tất.

## 11. Những sai lầm phân tích thường gặp

| Nhận định | Vì sao chưa đúng? |
|---|---|
| Cùng tập đoàn nên không cần công nợ nội bộ | Ranh giới sổ riêng và quy trình vẫn cần được ghi nhận, đối chiếu |
| Khác plant luôn là intercompany | Hai plant có thể cùng company code |
| Cùng company code thì không có chứng từ FI khi chuyển plant | Có thể khác valuation area và phát sinh cập nhật giá trị |
| Mọi chuyển vị trí tồn đều tạo chi phí | Có thể chỉ phân bố lại lượng trong cùng ngữ cảnh định giá |
| Hai bên dùng cùng mã tài khoản thì đã khớp | Cần đúng công ty, đối tác, tiền tệ, ngày và tham chiếu |
| Có tài khoản clearing nên khoản đã được tất toán | Tên tài khoản không chứng minh trạng thái thanh toán hoặc bù trừ |
| Một bên thanh toán nhà cung cấp thì mọi khoản nội bộ hết | Quan hệ với nhà cung cấp khác quan hệ giữa các đơn vị |
| Tổng nhóm cân đối nên từng công ty chắc đúng | Sai lệch đối ứng có thể bị che khi cộng tổng |
| Sales organization và plant khác công ty chỉ cần đổi plant | Cần kịch bản intercompany, dữ liệu và thiết lập phù hợp |

## 12. Bài tập tự kiểm tra

### Đề bài

Ba ca sau độc lập, không cộng dồn:

**Ca A:** P100 có hai storage location A và B, cùng vật tư và ngữ cảnh định giá. A có 40 đơn vị, B có 10. Chuyển một bước 8 từ A sang B, không có giao dịch khác.

**Ca B:** P100 và P110 cùng C100, là hai valuation area. Chuyển một bước 10 đơn vị có giá trị 50.000 VND/đơn vị theo giả định không chênh lệch. Tồn đầu nguồn 100, đích 20.

**Ca C:** C100 nhận hóa đơn chung 1.000.000 VND; chi phí chia C100 60%, C200 40%. Công nợ nhà cung cấp ở C100, cùng tiền tệ, không thuế, chưa thanh toán. Dùng nghiệp vụ FI nhiều company code đã được cấu hình.

Hãy nêu:

1. Ranh giới tổ chức quyết định kết quả của từng ca.
2. Số lượng hoặc số tiền cuối cần đối chiếu.
3. Khi nào cần chứng từ kế toán và khi nào không kỳ vọng chứng từ FI theo giả định?
4. Ca C có bắt buộc lập hóa đơn bán hàng nội bộ chỉ từ dữ kiện này không?
5. Nếu C100 có phải thu C200 400.000 nhưng C200 chỉ có phải trả C100 350.000 cùng tiền và cùng phạm vi, có thể đóng đối chiếu vì tổng sổ cái vẫn cân không?

### Gợi ý tự đối chiếu

**Ca A:** Ranh giới là storage location trong cùng plant và cùng ngữ cảnh định giá. A còn 32, B có 18, tổng plant 50. Kỳ vọng chứng từ vật tư; trong điều kiện của ca không đòi hỏi chứng từ FI chỉ vì chuyển kho.

**Ca B:** Ranh giới plant đồng thời là valuation area, nhưng cùng company code. Nguồn còn 90, đích có 30, tổng 120. Giá trị giảm ở nguồn và tăng ở đích đều 500.000 VND; giá trị tổng C100 không đổi theo giả định. Cần đối chiếu chứng từ vật tư và kế toán của thủ tục này, cùng các chiều tổ chức liên quan.

**Ca C:** Ranh giới là hai company code trong một nghiệp vụ FI. Chi phí C100 600.000, C200 400.000; phải trả nhà cung cấp ở C100 1.000.000. C100 có phải thu nội bộ 400.000, C200 có phải trả nội bộ 400.000. Kiểm tra từng chứng từ cân và liên kết đúng. Dữ kiện chưa tạo yêu cầu dùng SD intercompany billing; không tự thêm quy trình đó.

**Chênh 50.000:** Chưa thể đóng đối chiếu. Cần kiểm tra chứng từ, tham chiếu, đối tác, kỳ, trạng thái và các khoản điều chỉnh hoặc xử lý còn thiếu. Tổng sổ cái cân chỉ chứng minh các bút toán đã có đối ứng trong từng phạm vi, không chứng minh quan hệ giữa hai đơn vị đúng.

## 13. Tiêu chí hoàn thành phân tích

Một phân tích đủ dùng khi xác định rõ ranh giới tổ chức, tên quy trình, sự kiện ghi nhận, giá trị và bộ chứng từ mong đợi theo giả định. Kết quả thực tế phải được kiểm tra ở từng đơn vị, rồi nối giữa các đơn vị bằng tham chiếu và đối chiếu số lượng, giá trị, đối tác cùng trạng thái.

Khi đó, functional có thể giải thích vì sao hai giao dịch trông giống nhau lại có bút toán khác nhau, đồng thời chọn đúng điểm sửa khi sai lệch đến từ cấu trúc, dữ liệu chủ, thiết kế quy trình hoặc bước xử lý chưa hoàn tất.
