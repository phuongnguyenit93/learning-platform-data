# Thiết kế company code, controlling area và các quan hệ tổ chức liên quan

## Mục tiêu học tập

Cấu trúc tổ chức trong SAP xác định giao dịch thuộc đơn vị kế toán nào, chi phí được quản lý trong phạm vi nào và hoạt động mua, bán, sản xuất, logistics liên hệ với tài chính ra sao. Thiết kế cấu trúc chỉ theo sơ đồ phòng ban hoặc sao chép mã từ hệ thống khác có thể tạo sai lệch kéo dài trên dữ liệu chủ, chứng từ, bút toán và báo cáo.

Người làm SAP Functional cần bắt đầu từ nhu cầu hạch toán và quản trị, sau đó xác định company code, controlling area và các quan hệ với plant, mua hàng, bán hàng, đối tượng chi phí. Việc hệ thống cho phép lưu một đơn vị tổ chức chưa đủ chứng minh cấu trúc đó hỗ trợ đúng quy trình đầu cuối.

Sau bài học, bạn có thể:

- Phân biệt company code với controlling area và các chiều phân tích khác.
- Đánh giá phương án một hoặc nhiều company code trong một controlling area khi nền tảng cho phép.
- Kiểm tra điều kiện về hệ thống tài khoản, năm tài chính và tiền tệ trước khi gán tổ chức.
- Thiết kế các quan hệ với plant, tổ chức mua, tổ chức bán và đối tượng CO.
- Viết ma trận cấu trúc và tiêu chí kiểm chứng xuyên phân hệ.

Bài trình bày nguyên tắc nghiệp vụ và các điều kiện cần xem xét. Cơ chế cấu hình, phạm vi được thay đổi và những đơn vị được cung cấp sẵn phụ thuộc SAP ECC, SAP S/4HANA, release và edition. Cần xác minh hệ thống đích trước khi chọn mô hình hoặc thực hiện cấu hình.

## 1. Tách hai ranh giới kế toán và quản trị

### 1.1. Company code là phạm vi kế toán tài chính

Company code biểu diễn một đơn vị kế toán độc lập trong client, có thể lập báo cáo tài chính như bảng cân đối và kết quả kinh doanh cho phạm vi đó. Các chứng từ tài chính cần được ghi nhận vào đúng company code.

Một công ty thành viên có sổ sách riêng là tình huống thường dẫn tới một company code. Tuy nhiên, không nên biến cách ánh xạ thường gặp thành quy tắc rằng mọi địa điểm, chi nhánh hay bộ phận đều phải có company code riêng. Cần xác nhận ranh giới sổ sách và báo cáo với người phụ trách kế toán. [SAP Help — Organization of an Enterprise in the SAP System](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/2b7eb65334e6b54ce10000000a174cb4.html).

Các câu hỏi khi xác định company code:

- Phạm vi nào cần bộ sổ và báo cáo tài chính riêng?
- Giao dịch, công nợ, tồn và tài sản thuộc phạm vi kế toán nào?
- Quốc gia, tiền tệ, năm tài chính và các yêu cầu đã được xác nhận là gì?
- Các đơn vị có giao dịch với nhau theo mô hình nào?
- Khi phân tách hoặc sáp nhập, dữ liệu và trách nhiệm cần xử lý ra sao?

Một phòng kinh doanh cần báo cáo doanh số riêng chưa tự tạo nhu cầu company code mới. Có thể cần sales organization, profit center hoặc chiều báo cáo phù hợp; phải phân tích bản chất trước khi chọn đối tượng.

### 1.2. Controlling area là phạm vi quản lý chi phí

Controlling area là đơn vị tổ chức cho hệ thống kế toán chi phí. Nó tạo phạm vi chung để quản lý đối tượng CO, tập hợp, phân bổ và phân tích chi phí theo mô hình được triển khai.

Trong mô hình có thể lựa chọn cấu trúc, một controlling area có thể bao phủ một hoặc nhiều company code. Khi nhiều company code cùng nằm trong một controlling area, dữ liệu chi phí có thể được quản lý và đánh giá trong phạm vi chung, với những điều kiện tổ chức phù hợp. [SAP Help — Assigning Controlling Areas and Company Codes](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/7ae7ed5142de7131e10000000a174cb4.html?version=2025.002).

Đối với một company code tham gia CO trong mô hình tích hợp thông thường, xác định một controlling area chịu trách nhiệm; không gán cùng company code vào hai controlling area chỉ để phục vụ hai người quản lý khác nhau. Nhu cầu nhiều góc nhìn có thể cần các chiều và công cụ phân tích khác.

### 1.3. So sánh nhanh

| Tiêu chí | Company code | Controlling area |
|---|---|---|
| Mục đích chính | Kế toán tài chính của phạm vi được xác định | Kế toán và quản trị chi phí |
| Câu hỏi nổi bật | Tài sản, nợ, doanh thu, chi phí và công nợ thuộc đơn vị nào? | Chi phí thuộc trách nhiệm và đối tượng nào; được phân bổ ra sao? |
| Dữ liệu liên quan | Dữ liệu tài khoản, đối tác và chứng từ theo company code | Cost center, order và các thiết lập quản lý chi phí theo phạm vi CO |
| Quan hệ | Một company code tham gia CO có controlling area tương ứng | Có thể bao phủ một hoặc nhiều company code khi sản phẩm cho phép |
| Điều không thay thế | Không thay plant, kho hoặc cost center | Không thay company code hoặc cơ chế hợp nhất báo cáo |

Chung controlling area không làm các company code trở thành một đơn vị kế toán. Cũng không tự thực hiện loại trừ giao dịch nội bộ trong báo cáo hợp nhất.

## 2. Những đối tượng dễ bị dùng nhầm

| Khái niệm | Vai trò cần phân biệt |
|---|---|
| Client | Phạm vi hệ thống và dữ liệu ở cấp cao trong kiến trúc ERP; không chỉ là tên một công ty thành viên |
| Company trong SAP | Một đối tượng tổ chức kế toán riêng với company code; quan hệ và mục đích phải kiểm tra theo giải pháp, không coi hai tên là đồng nghĩa |
| Company code | Ranh giới kế toán tài chính |
| Controlling area | Ranh giới chung cho quản lý chi phí |
| Cost center | Trách nhiệm hoặc nơi tập hợp chi phí theo mô hình CO |
| Profit center | Góc nhìn trách nhiệm về kết quả và giá trị được phân loại |
| Plant | Đơn vị vận hành cho tồn, mua, sản xuất hoặc giao hàng theo thiết kế |
| Segment hoặc chiều báo cáo khác | Phân tích và trình bày báo cáo theo mô hình liên quan; không tự thay thế company code |
| Ledger | Góc nhìn sổ kế toán; không phải một nhà máy, một phòng ban hoặc một controlling area |

Trước khi thêm đơn vị tổ chức, hãy mô tả nhu cầu chưa được đáp ứng: cần một bộ sổ riêng, một trách nhiệm chi phí riêng, một nơi giữ tồn hay một chiều báo cáo. Chọn đối tượng dựa trên câu trả lời này.

## 3. Điều kiện cốt lõi khi gán company code vào controlling area

### 3.1. Hệ thống tài khoản hoạt động phải nhất quán

Các company code trong một controlling area phải dùng hệ thống tài khoản hoạt động phù hợp với phạm vi CO chung. Việc cùng mã tài khoản nhưng định nghĩa khác nhau giữa các đơn vị cũng tạo vấn đề, dù cấu hình có vẻ thống nhất.

Cần phân biệt:

- **Operating chart of accounts:** hệ thống tài khoản dùng cho hạch toán hoạt động và liên hệ quản trị trong mô hình này.
- **Country-specific chart of accounts hoặc số tài khoản thay thế:** đáp ứng cách trình bày địa phương theo giải pháp được xác nhận.
- **Group chart of accounts hoặc ánh xạ hợp nhất:** phục vụ mục đích tập đoàn theo mô hình báo cáo liên quan.

Hai company code có cùng ánh xạ tài khoản tập đoàn chưa có nghĩa đã cùng operating chart of accounts để gán chung controlling area. Cũng không cần giả định khác yêu cầu báo cáo địa phương thì bắt buộc phải tách controlling area ngay. Cần xem cách đáp ứng bằng tài khoản thay thế và mô hình báo cáo được hỗ trợ. [SAP Learning — Describing the Organizational Units on which Cost Center Accounting Is Based](https://learning.sap.com/courses/configuring-cost-center-accounting/describing-the-organizational-units-on-which-cost-center-accounting-is-based_c2f992a3-b04f-4bf0-ad28-55c5fa7fdc3b).

### 3.2. Năm tài chính phải tương thích theo điều kiện của sản phẩm

Không chỉ so tên fiscal year variant. Phải kiểm tra số kỳ thường, giới hạn thời gian và cách phân kỳ thực tế.

Trong tài liệu CO cho SAP S/4HANA on-premise, fiscal year variant của company code và controlling area có thể khác số kỳ đặc biệt nhưng phải khớp khung thời gian và không xung đột kỳ thường. Ví dụ hai phạm vi cùng có 12 kỳ thường từ tháng 1 đến tháng 12 có thể có số kỳ đặc biệt khác nhau theo điều kiện được hỗ trợ; một phạm vi tháng 1–12 và một phạm vi tháng 4–3 không thể mặc định là tương thích chỉ vì cùng 12 kỳ. [SAP Help — Fiscal Year Variant](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/c141de531ed3424de10000000a174cb4.html).

Đối với thiết kế có nhiều ledger hoặc mô hình kế toán song song, phải xác minh quy tắc áp dụng cho ledger liên quan CO và edition đích. Không dùng khả năng một ledger báo cáo khác năm tài chính để suy rằng mọi tổ hợp company code–controlling area đều hợp lệ.

### 3.3. Khác tiền tệ không tự động buộc tách controlling area

Nhiều company code có thể dùng tiền tệ company code khác nhau trong một controlling area nếu loại tiền tệ và cấu hình liên quan hỗ trợ. Cần thiết kế rõ:

| Loại thông tin | Câu hỏi cần trả lời |
|---|---|
| Tiền tệ giao dịch | Chứng từ phát sinh bằng tiền gì? |
| Tiền tệ company code | Phạm vi kế toán tài chính quản lý bằng tiền gì? |
| Tiền tệ controlling area | CO dùng tiền gì để quản lý và đánh giá chung? |
| Tiền tệ song song hoặc theo ledger | Giá trị cần được giữ trong những góc nhìn kế toán nào? |
| Quy đổi | Dùng nguồn, loại tỷ giá và ngày nào theo thiết kế? |

Tài liệu SAP ERP minh họa việc nhiều company code có các đồng tiền khác nhau cùng thuộc một controlling area, đồng thời nêu rằng lựa chọn currency type ảnh hưởng điều kiện gán. Vì vậy, không chỉ điền một mã tiền tệ cho controlling area rồi bỏ qua các quan hệ. [SAP Help — Specifying the Controlling Area Currency](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/f641de531ed3424de10000000a174cb4.html?version=6.17.latest).

Không cộng trực tiếp VND và USD trong đối chiếu. Phải chọn cùng biểu diễn tiền tệ và quy tắc chuyển đổi, đồng thời giữ khả năng truy về số tiền giao dịch khi phân tích sai lệch.

### 3.4. Edition có thể giới hạn lựa chọn cấu trúc

Không áp mô hình “tạo nhiều controlling area” cho mọi hệ thống. Tài liệu SAP S/4HANA Cloud Public Edition mô tả một controlling area cố định **A000**, với các điều kiện riêng về chart of accounts, fiscal year variant và tiền tệ. Điều này khác với giả định được tự do thiết kế nhiều controlling area trong một số môi trường khác. [SAP Help — Controlling Area](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/60bbd07a3b29421bbe3b87c0e1d9cfd6.html).

Do đó, thứ tự làm việc là xác nhận sản phẩm và edition, đọc điều kiện đúng release, rồi đánh giá phương án trong phạm vi được phép. Một phương án khái niệm hợp lý nhưng không được sản phẩm hỗ trợ không thể trở thành thiết kế thực thi.

## 4. Chọn quan hệ một–một hay một–nhiều khi hệ thống cho phép

### 4.1. Một controlling area cho một company code

Phương án này có thể phù hợp khi phạm vi quản trị chi phí độc lập hoặc có các khác biệt nền tảng không thể thống nhất trong một controlling area theo điều kiện hệ thống.

Điểm cần đánh giá:

- Các hoạt động quản lý chi phí có thực sự tách biệt không?
- Có cần phân bổ hoặc quản lý chi phí sản phẩm xuyên company code không?
- Dữ liệu và cấu hình phải duy trì lặp lại đến mức nào?
- Báo cáo chung sẽ tập hợp và đối chiếu từ các phạm vi riêng như thế nào?
- Nếu tổ chức thay đổi, các phụ thuộc chuyển đổi là gì?

Không tự tách controlling area cho từng nhà máy hoặc từng trưởng bộ phận. Cost center và các đối tượng quản trị khác có thể phù hợp hơn với nhu cầu phân trách nhiệm trong cùng một phạm vi chi phí.

### 4.2. Một controlling area cho nhiều company code

Phương án chung có thể hỗ trợ quản trị và phân bổ xuyên company code, giảm phân mảnh mô hình chi phí khi các điều kiện tài khoản, kỳ và tiền tệ được đáp ứng.

Những cam kết vận hành đi kèm cần được thiết kế:

- Ngữ nghĩa tài khoản và đối tượng CO được quản lý nhất quán.
- Lập kế hoạch, dữ liệu hoạt động và lịch xử lý chi phí có phối hợp.
- Đóng kỳ và các phụ thuộc giữa FI, CO, sản xuất được xác định.
- Phân quyền kiểm soát đúng các phạm vi người dùng được thao tác.
- Giao dịch xuyên company code có đầy đủ hạch toán và chứng từ cần thiết theo thiết kế.

Một controlling area chung không có nghĩa ai cũng được phân bổ cho mọi company code, hoặc các giao dịch giữa công ty tự động không cần xử lý kế toán. Cần xác minh quyền, loại giao dịch và cơ chế hạch toán liên quan.

### 4.3. Bảng câu hỏi ra quyết định

| Câu hỏi | Nếu câu trả lời là có hoặc chưa rõ |
|---|---|
| Có nhu cầu quản lý chi phí hoặc sản xuất xuyên company code trong CO? | Đánh giá phạm vi chung và các điều kiện kỹ thuật/nghiệp vụ |
| Các company code có cùng operating chart of accounts và nghĩa tài khoản? | Nếu chưa, cần kế hoạch thống nhất hoặc phương án khác |
| Năm tài chính và kỳ có tương thích? | Nếu chưa rõ, so cấu hình chi tiết trước khi gán |
| Tiền tệ và quy đổi có đáp ứng so sánh chung? | Chốt biểu diễn tiền tệ và kiểm thử các giao dịch liên quan |
| Các đơn vị có thể phối hợp dữ liệu và đóng kỳ? | Xác định lịch, trách nhiệm và điểm bàn giao |
| Edition cho phép các lựa chọn dự kiến? | Nếu không, thiết kế trong mô hình được sản phẩm cung cấp |
| Có yêu cầu tách dữ liệu hoặc quyền? | Thiết kế quyền và phạm vi phù hợp; không coi tách/chung controlling area là biện pháp duy nhất |

## 5. Nối cấu trúc tài chính với vận hành

### 5.1. Plant và storage location

Trong quan hệ tổ chức tiêu chuẩn, một plant thuộc một company code; một company code có thể có nhiều plant. Storage location phân chia tồn trong plant và không tạo bộ sổ kế toán riêng.

Thiết kế này giúp nối hoạt động vận hành với phạm vi kế toán. Khi có giao dịch xuyên company code, cần nhận diện nó từ quan hệ tổ chức và thiết kế đúng biến thể; không gán cùng một plant vào hai company code chỉ vì hai đơn vị cùng dùng địa điểm vật lý. [SAP Help — Link between Sales and Distribution and Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/898ac95360267214e10000000a174cb4.html).

Mức định giá vật tư và các quy tắc liên quan phải được xác minh riêng trong hệ thống đích. Không suy ra cách xác định tài khoản hoặc phạm vi giá chỉ từ số lượng plant.

### 5.2. Purchasing organization

Tổ chức mua có thể phụ trách một hoặc nhiều plant. Trong mô hình mua xuyên company code được hỗ trợ, purchasing organization không được gán cứng vào một company code; các plant cần được gán phù hợp để nó phục vụ nhu cầu mua.

Ngược lại, nếu purchasing organization được gán một company code, phạm vi plant gán vào phải thỏa điều kiện company code liên quan. Quan hệ mua–plant vẫn cần được thiết lập; chỉ gán purchasing organization vào company code chưa đủ. [SAP Learning — Identifying the Organizational Units in Procurement](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/identifying-the-organizational-units-in-procurement).

Mua hàng tập trung không làm biến mất company code chịu công nợ hoặc plant nhận hàng. Trên chứng từ cụ thể vẫn phải xác định đúng chủ thể kế toán và nơi nhận theo loại giao dịch.

### 5.3. Sales organization và nơi giao hàng

Một sales organization gắn với một company code trong mô hình tổ chức chuẩn; một company code có thể có nhiều sales organization. Plant giao hàng được gán theo quan hệ bán hàng thích hợp và có thể thuộc company code khác trong biến thể bán hàng liên công ty được thiết kế đầy đủ.

Không buộc mọi plant được một sales organization sử dụng phải thuộc cùng company code bằng một giả định không được kiểm tra. Nhưng cũng không mở một quan hệ xuyên công ty rồi xử lý như bán nội bộ trong cùng company code. Cần xác minh chứng từ nội bộ, điều kiện, công nợ và tác động kế toán của biến thể tương ứng. [SAP Help — Sales Organization](https://help.sap.com/docs/SAP_ERP/cb7b96d71e9c486e897c8fb57d5669a8/a614c453f57eb44ce10000000a174cb4.html).

### 5.4. Cost center, order và nguồn lực sản xuất

Cost center và các đối tượng chi phí cần được tạo trong controlling area thích hợp, với thông tin company code và thời hạn hiệu lực theo mô hình của chúng. Work center và dữ liệu sản xuất liên quan phải dẫn tới đối tượng quản trị phù hợp nếu được dùng để ghi nhận hoạt động hoặc chi phí.

Một lệnh sản xuất thực hiện tại plant đúng nhưng nhận chi phí về đối tượng sai vẫn tạo sai báo cáo quản trị. Vì vậy, kiểm chứng cấu trúc phải đi tới dữ liệu chủ và chứng từ thực tế, không dừng ở quan hệ gán tổ chức.

## 6. Ví dụ thiết kế cho hai đơn vị kế toán

### 6.1. Dữ kiện nghiệp vụ và giới hạn

Tập đoàn giả lập A có hai đơn vị cần bộ sổ tài chính riêng:

| Dữ kiện | Đơn vị thương mại | Đơn vị sản xuất |
|---|---|---|
| Company code dự kiến | VN01 | VN02 |
| Tiền tệ company code | VND | VND |
| Operating chart of accounts | ZCOA | ZCOA |
| Năm tài chính | Tháng 1 đến tháng 12, 12 kỳ thường | Tháng 1 đến tháng 12, 12 kỳ thường |
| Plant | HN01: kho phân phối | BN01 và HP01: sản xuất |
| Tổ chức bán | S101 | S201 nếu có phạm vi bán được giao |
| Nhu cầu CO | Theo dõi chi phí hỗ trợ và phân bổ cho nơi sử dụng | Theo dõi chi phí nhà máy, lệnh và hoạt động |

Nhu cầu đã xác định: quản lý chi phí trong một mô hình chung và phân bổ chi phí hỗ trợ giữa hai đơn vị khi có cơ sở được chấp nhận. Giả định nền tảng đích cho phép chọn và cấu hình controlling area theo mô hình một–nhiều; dữ kiện pháp lý, kế toán và phạm vi địa phương của ví dụ đã được bên có trách nhiệm xác nhận cho mục đích học tập.

Nếu đích là Public Edition với controlling area được cung cấp cố định, phải ánh xạ nhu cầu vào cấu trúc được hỗ trợ thay vì tạo mã controlling area tự chọn như ví dụ sau.

### 6.2. Phương án khái niệm

Đề xuất controlling area **VNCO** bao phủ VN01 và VN02, với cơ sở tài khoản, kỳ và tiền tệ được xác nhận phù hợp. Tạo các đối tượng chi phí riêng cho trách nhiệm quản trị của từng company code.

```mermaid
flowchart TD
    CA[Controlling area VNCO] --> C1[Company code VN01]
    CA --> C2[Company code VN02]
    C1 --> P1[Plant HN01]
    C2 --> P2[Plant BN01]
    C2 --> P3[Plant HP01]
    C1 --> S1[Sales organization S101]
    C2 --> S2[Sales organization S201]
    PO[Purchasing organization PCTR] -. phục vụ mua .-> P1
    PO -. phục vụ mua .-> P2
    PO -. phục vụ mua .-> P3
```

Các mũi tên liền trong sơ đồ biểu diễn quan hệ gán của ví dụ, không khẳng định mọi đối tượng đều là cấp con của cùng một cây kỹ thuật. Purchasing organization PCTR được thiết kế phục vụ plant của hai company code và không gán vào một company code trong mô hình mua xuyên công ty này. Cần kiểm tra khả năng và quy trình cấu hình thực tế của đích.

### 6.3. Ma trận gán cần quản lý

| Đối tượng | Gán hoặc phạm vi | Điều cần xác nhận |
|---|---|---|
| VN01 | VNCO | ZCOA, kỳ và tiền tệ phù hợp |
| VN02 | VNCO | ZCOA, kỳ và tiền tệ phù hợp |
| HN01 | VN01 | Giao dịch tồn và kế toán thuộc phạm vi đúng |
| BN01, HP01 | VN02 | Nhận/xuất sản xuất và đối tượng chi phí đúng |
| PCTR | HN01, BN01, HP01 | Đúng mô hình cross-company purchasing; chứng từ cụ thể vẫn có tổ chức phù hợp |
| S101 | VN01 | Dữ liệu bán và chuyển kế toán đúng phạm vi |
| S201 | VN02 | Chỉ đưa vào nếu có nhu cầu bán độc lập đã xác định |
| Cost center hỗ trợ | VNCO và VN01 trong dữ liệu liên quan | Người chịu trách nhiệm, thời hạn và cơ sở phân bổ |
| Cost center nhà máy | VNCO và VN02 trong dữ liệu liên quan | Dữ liệu nguồn lực và đối tượng nhận hoạt động đúng |

Không tạo S201 chỉ vì sơ đồ muốn đối xứng. Mỗi đơn vị tổ chức cần có mục đích và quy trình sử dụng, không chỉ có tên và mã.

### 6.4. Kiểm chứng luồng chi phí quản trị

Giả sử cost center hỗ trợ ở VN01 có **12.000.000 VND** chi phí thuộc phạm vi phân tích. Theo cơ sở phân bổ đã chốt, chuyển **3.000.000 VND** cho cost center nhà máy ở VN02. Ca chỉ minh họa dòng CO, không mô tả toàn bộ chứng từ liên công ty hoặc kết luận về nghĩa vụ thanh toán.

| Đối tượng | Trước phân bổ | Tác động phân bổ theo CO | Sau phân bổ |
|---|---|---|---|
| Cost center hỗ trợ VN01 | 12.000.000 | Ghi Có 3.000.000 | 9.000.000 VND |
| Cost center nhà máy VN02 | 0 | Ghi Nợ 3.000.000 | 3.000.000 VND |
| Tổng chi phí của hai đối tượng trong ca | 12.000.000 | Tổng tác động nội bộ bằng không | 12.000.000 VND |

Kết quả chứng minh chi phí được phân trách nhiệm lại, không tạo thêm 3.000.000 VND chi phí bên ngoài để cộng vào tổng 12.000.000. Cần kiểm tra chứng từ, tài khoản hoặc dòng phân bổ, đối tượng gửi/nhận, company code, tiền tệ và thời điểm.

Đối với tác động FI xuyên company code, phải thiết kế và đối chiếu các dòng, tài khoản trung gian hoặc chứng từ phát sinh theo cơ chế của hệ thống thực tế. Không dùng bảng CO trên để tự suy ra khoản phải thu/phải trả, hóa đơn nội bộ hoặc tiền đã chuyển giữa hai công ty.

### 6.5. Khi dữ kiện thay đổi

Nếu VN02 chuyển sang một năm tài chính khác, hoặc dùng operating chart of accounts không thể thống nhất, phương án VNCO chung cần được đánh giá lại theo điều kiện đích. Nếu chỉ tiền tệ VN02 đổi sang đồng khác, chưa đủ để kết luận phải tách controlling area; cần xem lại currency type, quy đổi và báo cáo.

Nếu doanh nghiệp chỉ muốn biết chi phí từng nhà máy mà không cần bộ sổ riêng cho mỗi nhà máy, không tạo thêm company code chỉ để tách báo cáo. Hãy đánh giá plant, cost center, profit center và chiều phân tích phù hợp trước.

## 7. Trình tự thiết kế và cấu hình có thể kiểm chứng

### Bước 1 — Xác nhận nền tảng và ranh giới nghiệp vụ

Ghi sản phẩm, release, edition và môi trường đích. Thu thập ranh giới kế toán, quản trị, địa điểm, mua/bán và sản xuất. Tách dữ kiện đã xác minh khỏi giả định.

### Bước 2 — Xây ma trận nhu cầu và quan hệ

Liệt kê company code, controlling area, tài khoản, kỳ, tiền tệ, plant, tổ chức mua/bán và đối tượng chi phí liên quan. Với mỗi quan hệ, ghi lý do và quy trình cần hỗ trợ.

Không biến toàn bộ sơ đồ thành một cây theo đường quản lý nhân sự. Quan hệ mua, bán và phạm vi chi phí có thể cắt qua nhiều đơn vị vận hành.

### Bước 3 — So điều kiện trước khi cấu hình

Kiểm tra chart of accounts, nội dung tài khoản, kỳ thường/kỳ đặc biệt, currency type và các giới hạn edition. Đánh giá nhu cầu kế toán song song hoặc đa tiền tệ nếu có.

Nếu điều kiện chưa rõ, tiếp tục làm rõ mục tiêu và dữ liệu nhưng chưa xác nhận quan hệ gán là khả thi. Đừng tạo tạm một controlling area khác để né nguyên nhân chưa hiểu.

### Bước 4 — Thực hiện theo công cụ cấu hình được hỗ trợ

Trong môi trường có IMG phù hợp, các hoạt động tổ chức được thực hiện qua cấu hình được cung cấp, chẳng hạn phần duy trì controlling area và gán company code. Public Edition sử dụng môi trường cấu hình và đơn vị được hỗ trợ tương ứng; không áp nguyên đường giao dịch của edition khác.

Ghi giá trị cấu hình đã chọn, phụ thuộc, người thực hiện, môi trường và cách chuyển thay đổi theo quy trình dự án. Chỉ sao chép đơn vị mẫu sau khi hiểu các dữ liệu và thiết lập phụ thuộc được sao chép cùng.

### Bước 5 — Chuẩn bị dữ liệu chủ theo tổ chức mới

Tài khoản, BP/customer/supplier, vật tư, cost center, profit center, nguồn lực và các dữ liệu sản xuất cần được mở hoặc duy trì trong phạm vi đúng. Quan hệ tổ chức mới không tự làm mọi dữ liệu chủ sẵn sàng.

### Bước 6 — Chạy các giao dịch đại diện

Kiểm tra mua–nhận–hóa đơn, bán–giao–hóa đơn, sản xuất–xuất dùng–nhận thành phẩm và dòng chi phí phù hợp với phạm vi dự án. Đối chiếu tổ chức trên chứng từ và các bút toán, không chỉ thông báo lưu thành công.

### Bước 7 — Kiểm tra quyền, báo cáo và đóng kỳ

Xác nhận người dùng được truy cập và xử lý đúng phạm vi. Kiểm tra báo cáo theo company code, controlling area và đối tượng quản trị, với tiền tệ và ngày chốt rõ. Thử công việc đóng kỳ hoặc phụ thuộc quan trọng theo yêu cầu.

## 8. Bộ kiểm chứng tối thiểu cho cấu trúc

| Phép kiểm | Bằng chứng mong đợi |
|---|---|
| Quan hệ company code–controlling area | Đúng phạm vi gán; các điều kiện tài khoản, kỳ, tiền tệ được xác nhận |
| Mua tồn kho tại mỗi plant | Company code, plant, đối tác và phạm vi mua đúng; nhận hàng và hóa đơn tạo kết quả tài chính phù hợp |
| Xuất dùng cho đối tượng chi phí | Giá trị về đúng cost center/order, company code và controlling area |
| Sản xuất tại plant liên quan | Vật tư, hoạt động, lệnh và giá trị đầu ra gắn đúng phạm vi tổ chức |
| Bán và lập hóa đơn | Sales organization, plant giao, chứng từ và chuyển kế toán đúng; biến thể liên công ty được phân biệt |
| Phân bổ xuyên company code nếu có | Đúng gửi/nhận, tiền tệ, cơ sở tính, chứng từ và tác động FI/CO theo thiết kế |
| Báo cáo đa phạm vi | Tổng và chi tiết đối chiếu được với chứng từ trong cùng biểu diễn tiền tệ, kỳ và bộ lọc |
| Giới hạn quyền | Vai trò chỉ thực hiện hoặc xem đúng phạm vi đã thiết kế |
| Đóng kỳ | Trình tự và phụ thuộc giữa đơn vị, FI/CO và sản xuất vận hành được |

Một báo cáo chi phí chung chạy được không chứng minh cấu trúc mua hoặc bán đúng. Ngược lại, tạo được đơn mua chưa chứng minh phân bổ chi phí và đóng kỳ của controlling area chung phù hợp.

## 9. Sai lầm thường gặp và cách nhận diện

| Sai lầm | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Mỗi địa điểm một company code | Tăng số bộ sổ dù chỉ cần phân chia tồn hoặc báo cáo địa điểm | Xác định lại ranh giới kế toán và vai trò plant/kho |
| Mỗi phòng ban một controlling area | Phân mảnh đối tượng và không phân bổ theo nhu cầu | Xem nhu cầu cost center/profit center và phạm vi CO chung |
| Chung tập đoàn thì tự động chung controlling area | Chưa so tài khoản, kỳ, tiền tệ và edition | Kiểm tra từng điều kiện trước khi gán |
| Khác tiền tệ thì bắt buộc tách CO | Bỏ qua currency type và khả năng biểu diễn song song | Thiết kế tiền tệ và kiểm thử theo hệ thống đích |
| Cùng 12 kỳ thì chắc tương thích | Năm tài chính bắt đầu hoặc giới hạn kỳ khác nhau | So lịch kỳ chi tiết, không chỉ số lượng |
| Cùng mã tài khoản là cùng nghĩa | Các đơn vị phân loại cùng tài khoản khác bản chất | Thống nhất ngữ nghĩa và quy tắc hạch toán |
| Chung controlling area thì không còn giao dịch liên công ty | Bỏ qua chứng từ và hạch toán xuyên company code | Thiết kế riêng biến thể vận hành, FI và đối chiếu liên quan |
| Cấu hình xong coi như hoàn tất | Dữ liệu chủ hoặc quyền chưa sẵn sàng | Chạy quy trình đại diện và lưu bằng chứng |

Các thay đổi cấu trúc sau khi đã có dữ liệu giao dịch có thể ảnh hưởng rộng đến lịch sử, số dư, đối tượng và báo cáo. Không sửa quan hệ tổ chức trực tiếp chỉ để một chứng từ mới chạy được; cần đánh giá phụ thuộc và phương án thay đổi được hỗ trợ.

## 10. Bài tập tự đối chiếu

### Đề bài

Một doanh nghiệp dùng nền tảng cho phép thiết kế nhiều controlling area. Có ba company code:

| Company code | Operating chart of accounts | Năm tài chính | Tiền tệ |
|---|---|---|---|
| A100 | ZOP1 | Tháng 1–12, 12 kỳ thường | VND |
| A200 | ZOP1 | Tháng 1–12, 12 kỳ thường | USD |
| A300 | ZOP2 | Tháng 4–3, 12 kỳ thường | VND |

A100 và A200 có nhu cầu phân bổ chi phí chung. A300 cần được xem trên báo cáo tập đoàn, nhưng chưa có nhu cầu phân bổ CO chung. Một quản lý đề nghị gán cả ba vào một controlling area vì “đều có 12 kỳ và cùng tập đoàn”. Một quản lý khác muốn tách A200 chỉ vì USD khác VND.

Hãy đánh giá hai ý kiến và nêu bằng chứng còn cần trước khi chốt phương án.

### Tự đối chiếu

Không đủ căn cứ gán cả ba vào một controlling area. A300 khác operating chart of accounts và khác khung năm tài chính; cùng 12 kỳ thường không làm các kỳ tương thích. Nhu cầu báo cáo tập đoàn không tự đồng nghĩa phải chung controlling area.

A100 và A200 là ứng viên cho controlling area chung vì có nhu cầu và nền tảng tài khoản/kỳ phù hợp theo dữ kiện, nhưng vẫn phải xác minh chi tiết tài khoản, kỳ, currency type, cấu hình tiền tệ, mô hình kế toán, quyền và vận hành đóng kỳ. Khác VND/USD chưa tự động buộc tách; phải đánh giá khả năng tiền tệ của mô hình được chọn.

Đối với A300, cần đánh giá phạm vi CO riêng hoặc phương án tổ chức khác phù hợp với yêu cầu và sản phẩm, đồng thời xác định cơ chế báo cáo tập đoàn độc lập. Không đổi năm tài chính hay tài khoản của đơn vị chỉ để phù hợp một sơ đồ khi chưa có quyết định nghiệp vụ và phân tích tác động.

Thiết kế company code và controlling area tốt bắt đầu từ ranh giới kế toán, nhu cầu quản trị và điều kiện nền tảng. Kết quả cần được chứng minh bằng các quan hệ tổ chức, dữ liệu chủ và giao dịch thực tế, để lượng, giá trị, công nợ và chi phí đi đúng nơi trong toàn bộ chuỗi nghiệp vụ.